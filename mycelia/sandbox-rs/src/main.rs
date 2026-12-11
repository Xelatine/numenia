//! Mycelia sandbox engine — a bridge, not an actor.
//!
//! This binary owns what is allowed by the S46-B law: loading a MJCF,
//! stepping MuJoCo, applying a force vector sent by the caller, clamping
//! targets to physical limits, and exposing measurements.  It composes no
//! movement: there is no gait, no pose, no jump and no text-to-action table.
//! Every motor value must arrive as a named input `[motor, id, value]` from
//! the matter (a learned policy checkpoint).  The only built-in behaviour is
//! the safety layer: physical limits and an explicit emergency stop.
//!
//! Direct-force actuators (`motor`) get a small PD loop so the matter can
//! speak in joint angles; position servos are driven directly.  The PD gains
//! are transmission constants, not a skill.

use std::io::{self, BufRead, Write};
use std::sync::Arc;
use std::time::Instant;

use mujoco_rs::prelude::*;
use serde_json::{json, Value};

const PD_KP: f64 = 80.0;
const PD_KD: f64 = 2.0;
const JNT_FREE: i32 = 0;
const JNT_SLIDE: i32 = 2;
const JNT_HINGE: i32 = 3;
const BIAS_AFFINE: i32 = 1;
const SATURATION_RATIO: f64 = 0.99;

fn norm(text: &str) -> String {
    text.to_lowercase()
        .replace('é', "e").replace('è', "e").replace('ê', "e")
        .replace('à', "a").replace('â', "a").replace('î', "i")
        .replace('ï', "i").replace('ô', "o").replace('ù', "u")
        .replace('û', "u").replace('ç', "c").replace('\'', " ")
}

#[derive(Clone, Debug)]
struct Actuator {
    index: usize,
    name: String,
    joint_name: String,
    joint_type: i32,
    qposadr: usize,
    dofadr: usize,
    direct: bool,
    position: bool,
    ctrl_low: f64,
    ctrl_high: f64,
    cmd_low: f64,
    cmd_high: f64,
    home: f64,
}

#[derive(Clone, Debug)]
struct Joint {
    name: String,
    joint_type: i32,
    qposadr: usize,
    low: f64,
    high: f64,
}

#[derive(Clone, Debug)]
struct ForceState {
    body_id: usize,
    body: String,
    force: [f64; 3],
    torque: [f64; 3],
    duration: f64,
    until: f64,
    seq: u64,
}

struct Sandbox {
    path: String,
    data: MjData<Arc<MjModel>>,
    actuators: Vec<Actuator>,
    joints: Vec<Joint>,
    root_body: usize,
    body_names: Vec<(usize, String)>,
    has_free: bool,
    timestep: f64,
    substeps: usize,
    /// The only motor values the bridge will use.  They start at the model's
    /// home keyframe (a physical rest state), and change only through named
    /// inputs.  This vector is never animated by a built-in pattern.
    targets: Vec<f64>,
    /// Number of accepted named-input messages since load/reset.
    input_seq: u64,
    /// Last accepted chain, for provenance.  Kept as the exact list sent.
    last_input: Option<Value>,
    /// Emergency stop leaves the body holding its measured pose.  It is a
    /// guard, not a competence: it never adds motion, it only freezes.
    estop: bool,
    steps: u64,
    time: f64,
    force_state: Option<ForceState>,
    force_seq: u64,
}

impl Sandbox {
    fn new(path: &str) -> Result<Self, String> {
        let model = Arc::new(MjModel::from_xml(path).map_err(|error| error.to_string())?);
        let mut data = MjData::new(model.clone());
        let ffi_model = model.ffi();
        let has_free = (0..ffi_model.njnt as usize)
            .any(|index| unsafe { *ffi_model.jnt_type.add(index) } == JNT_FREE);
        let root_body = if ffi_model.nbody > 1 && has_free { 1 } else { 1.min(ffi_model.nbody.saturating_sub(1) as usize) };
        if ffi_model.nkey > 0 {
            data.reset_keyframe(0).map_err(|error| error.to_string())?;
        } else {
            data.reset();
        }
        let nu = ffi_model.nu as usize;
        if ffi_model.nkey > 0 {
            for index in 0..nu {
                let value = unsafe { *ffi_model.key_ctrl.add(index) };
                data.ctrl_mut()[index] = value;
            }
        }
        data.forward();

        let home_qpos = data.qpos().to_vec();
        let mut actuators = Vec::with_capacity(nu);
        for index in 0..nu {
            let joint_id = unsafe { *ffi_model.actuator_trnid.add(index * 2) } as usize;
            let valid = joint_id < ffi_model.njnt as usize;
            let joint_type = if valid { unsafe { *ffi_model.jnt_type.add(joint_id) } } else { -1 };
            let qposadr = if valid { (unsafe { *ffi_model.jnt_qposadr.add(joint_id) }) as usize } else { 0 };
            let dofadr = if valid { (unsafe { *ffi_model.jnt_dofadr.add(joint_id) }) as usize } else { 0 };
            let hingeish = valid && (joint_type == JNT_HINGE || joint_type == JNT_SLIDE);
            let bias = unsafe { *ffi_model.actuator_biastype.add(index) };
            let bias_gain = unsafe { *ffi_model.actuator_biasprm.add(index * 3 + 1) };
            let position = hingeish && bias == BIAS_AFFINE && bias_gain.abs() > 1e-9;
            let direct = hingeish && !position;
            let limited = unsafe { *ffi_model.actuator_ctrllimited.add(index) };
            let (mut ctrl_low, mut ctrl_high) = (
                unsafe { *ffi_model.actuator_ctrlrange.add(index * 2) },
                unsafe { *ffi_model.actuator_ctrlrange.add(index * 2 + 1) },
            );
            if !limited || ctrl_high <= ctrl_low {
                ctrl_low = -1.0;
                ctrl_high = 1.0;
            }
            let (cmd_low, cmd_high, home) = if direct && valid {
                let jlimited = unsafe { *ffi_model.jnt_limited.add(joint_id) };
                let low = if jlimited { unsafe { *ffi_model.jnt_range.add(joint_id * 2) } } else { -std::f64::consts::PI };
                let high = if jlimited { unsafe { *ffi_model.jnt_range.add(joint_id * 2 + 1) } } else { std::f64::consts::PI };
                (low, high, home_qpos[qposadr])
            } else {
                (ctrl_low, ctrl_high, data.ctrl()[index])
            };
            let name = model.id_to_name(MjtObjBase::mjOBJ_ACTUATOR, index).unwrap_or("actuator").to_string();
            let joint_name = if valid {
                model.id_to_name(MjtObjBase::mjOBJ_JOINT, joint_id).unwrap_or("joint").to_string()
            } else { String::new() };
            actuators.push(Actuator {
                index, name, joint_name, joint_type, qposadr, dofadr,
                direct, position, ctrl_low, ctrl_high,
                cmd_low, cmd_high, home,
            });
        }

        let mut joints = Vec::new();
        for index in 0..ffi_model.njnt as usize {
            let joint_type = unsafe { *ffi_model.jnt_type.add(index) };
            if joint_type != JNT_HINGE && joint_type != JNT_SLIDE { continue; }
            let limited = unsafe { *ffi_model.jnt_limited.add(index) };
            let low = if limited { unsafe { *ffi_model.jnt_range.add(index * 2) } } else { -std::f64::consts::PI };
            let high = if limited { unsafe { *ffi_model.jnt_range.add(index * 2 + 1) } } else { std::f64::consts::PI };
            joints.push(Joint {
                name: model.id_to_name(MjtObjBase::mjOBJ_JOINT, index).unwrap_or("joint").to_string(),
                joint_type,
                qposadr: unsafe { *ffi_model.jnt_qposadr.add(index) } as usize,
                low, high,
            });
        }

        let mut body_names = Vec::new();
        for index in 1..ffi_model.nbody as usize {
            body_names.push((index, model.id_to_name(MjtObjBase::mjOBJ_BODY, index).unwrap_or("body").to_string()));
        }
        let targets = actuators.iter().map(|actuator| actuator.home).collect::<Vec<_>>();
        let timestep: f64 = ffi_model.opt.timestep;
        let substeps = (0.02 / timestep).round().max(1.0) as usize;
        Ok(Self {
            path: path.to_string(), data, actuators, joints, root_body, body_names,
            has_free, timestep, substeps, targets,
            input_seq: 0, last_input: None, estop: false,
            steps: 0, time: 0.0, force_state: None, force_seq: 0,
        })
    }

    fn root_name(&self) -> String {
        self.body_names.iter().find(|(id, _)| *id == self.root_body).map(|(_, name)| name.clone()).unwrap_or_else(|| "base".into())
    }

    fn body_id(&self, body: &str) -> Option<usize> {
        if body.is_empty() || body == "base" { return Some(self.root_body); }
        if let Ok(id) = body.parse::<usize>() { return self.body_names.iter().any(|(i, _)| *i == id).then_some(id); }
        let needle = norm(body);
        self.body_names.iter().find(|(_, name)| norm(name) == needle)
            .or_else(|| self.body_names.iter().find(|(_, name)| norm(name).contains(&needle)))
            .map(|(id, _)| *id)
    }

    fn find_actuator(&self, name: &Value) -> Option<&Actuator> {
        if let Some(index) = name.as_u64() {
            self.actuators.iter().find(|item| item.index == index as usize)
        } else {
            let needle = norm(name.as_str().unwrap_or(""));
            self.actuators.iter().find(|item| norm(&item.name) == needle || norm(&item.joint_name) == needle)
                .or_else(|| self.actuators.iter().find(|item| norm(&item.name).contains(&needle) || norm(&item.joint_name).contains(&needle)))
        }
    }

    fn target(&self, actuator: &Actuator) -> f64 {
        self.targets.get(actuator.index).copied().unwrap_or(actuator.home)
            .clamp(actuator.cmd_low, actuator.cmd_high)
    }

    /// One named input: `[type = moteur, id, valeur]`.  The bridge only
    /// clips it to the joint's physical range; it never chooses the value.
    fn set_named_target(&mut self, actuator_id: &Value, value: f64) -> Result<(String, f64), String> {
        if !value.is_finite() { return Err("valeur non finie".into()); }
        let found = self.find_actuator(actuator_id).ok_or_else(|| "actionneur inconnu".to_string())?.clone();
        let clipped = value.clamp(found.cmd_low, found.cmd_high);
        self.targets[found.index] = clipped;
        Ok((found.name, clipped))
    }

    fn named_inputs(&mut self, motors: &Value, source: &str, intent: &str) -> Result<usize, String> {
        let entries = motors.as_array().ok_or_else(|| "motors doit être une liste d'entrées nommées".to_string())?;
        if entries.is_empty() { return Err("aucune entrée moteur".into()); }
        let mut applied = Vec::with_capacity(entries.len());
        for entry in entries {
            let id = entry.get("id").or_else(|| entry.get("actuator")).ok_or_else(|| "entrée sans id".to_string())?;
            let value = entry.get("value").and_then(Value::as_f64).ok_or_else(|| "entrée sans valeur numérique".to_string())?;
            let (name, clipped) = self.set_named_target(id, value)?;
            applied.push(json!({"type": "moteur", "id": name, "value": clipped}));
        }
        self.input_seq += 1;
        self.estop = false;
        self.last_input = Some(json!({
            "seq": self.input_seq,
            "channel": "entrées_nommées",
            "source": if source.is_empty() { "inconnue" } else { source },
            "intent": if intent.is_empty() { "aucune" } else { intent },
            "at_s": self.time,
            "motors": applied,
            "count": entries.len(),
        }));
        Ok(entries.len())
    }

    fn input_ack(&self) -> Value {
        json!({
            "ok": true,
            "ack": true,
            "seq": self.input_seq,
            "provenance": self.last_input,
            "targets": self.actuators.iter().map(|actuator| self.target(actuator)).collect::<Vec<_>>(),
        })
    }

    fn set_body_force(&mut self, body_id: usize, force: [f64; 3], torque: [f64; 3]) {
        let name = self.body_names.iter().find(|(id, _)| *id == body_id).map(|(_, name)| name.clone());
        if let Some(name) = name {
            if let Some(info) = self.data.body(&name) {
                if let Ok(mut view) = info.try_view_mut(&mut self.data) {
                    for index in 0..3 {
                        view.xfrc_applied[index] = force[index];
                        view.xfrc_applied[index + 3] = torque[index];
                    }
                }
            }
        }
    }

    fn clear_body_force(&mut self, body_id: usize) {
        self.set_body_force(body_id, [0.0; 3], [0.0; 3]);
    }

    fn clear_forces(&mut self) {
        self.clear_body_force(self.root_body);
        if let Some(force) = &self.force_state {
            let body_id = force.body_id;
            if body_id != self.root_body { self.clear_body_force(body_id); }
        }
    }

    fn clear_force(&mut self) {
        if let Some(old) = self.force_state.take() { self.clear_body_force(old.body_id); }
        self.clear_body_force(self.root_body);
    }

    fn apply_force(&mut self, body: &str, force: [f64; 3], torque: [f64; 3], duration: f64) -> Result<(), String> {
        if !force.iter().chain(torque.iter()).all(|value| value.is_finite()) {
            return Err("force ou couple non fini".into());
        }
        let body_id = self.body_id(body).ok_or_else(|| format!("corps inconnu : {body}"))?;
        let magnitude = (force[0] * force[0] + force[1] * force[1] + force[2] * force[2]).sqrt();
        let spin = (torque[0] * torque[0] + torque[1] * torque[1] + torque[2] * torque[2]).sqrt();
        if magnitude < 1e-9 && spin < 1e-9 {
            return Err("force nulle ou invalide".into());
        }
        let scale = if magnitude > 500.0 { 500.0 / magnitude } else { 1.0 };
        let spin_scale = if spin > 200.0 { 200.0 / spin } else { 1.0 };
        let duration = duration.clamp(0.02, 30.0);
        let previous_seq = self.force_state.as_ref().map_or(0, |state| state.seq);
        if let Some(old) = self.force_state.take() { self.clear_body_force(old.body_id); }
        self.force_state = Some(ForceState {
            body_id,
            body: self.body_names.iter().find(|(id, _)| *id == body_id).map(|(_, name)| name.clone()).unwrap_or_else(|| "base".into()),
            force: [force[0] * scale, force[1] * scale, force[2] * scale],
            torque: [torque[0] * spin_scale, torque[1] * spin_scale, torque[2] * spin_scale],
            duration,
            until: self.time + duration,
            seq: previous_seq + 1,
        });
        Ok(())
    }

    fn step(&mut self, count: usize) {
        for _ in 0..count {
            self.clear_forces();
            if let Some(force) = self.force_state.clone() {
                if self.time <= force.until {
                    self.set_body_force(force.body_id, force.force, force.torque);
                } else {
                    self.force_state = None;
                }
            }
            for actuator in &self.actuators {
                let target = self.target(actuator);
                let index = actuator.index;
                let value = if actuator.direct {
                    let position = self.data.qpos().get(actuator.qposadr).copied().unwrap_or(0.0);
                    let velocity = self.data.qvel().get(actuator.dofadr).copied().unwrap_or(0.0);
                    (PD_KP * (target - position) - PD_KD * velocity).clamp(actuator.ctrl_low, actuator.ctrl_high)
                } else {
                    target.clamp(actuator.ctrl_low, actuator.ctrl_high)
                };
                self.data.ctrl_mut()[index] = value;
            }
            for _ in 0..self.substeps { self.data.step(); }
            self.steps += 1;
            self.time += self.substeps as f64 * self.timestep;
        }
    }

    fn freeze_at_measured_pose(&mut self) {
        for actuator in &self.actuators {
            let measured = if actuator.direct {
                self.data.qpos().get(actuator.qposadr).copied().unwrap_or(actuator.home)
            } else {
                self.data.ctrl().get(actuator.index).copied().unwrap_or(actuator.home)
            };
            self.targets[actuator.index] = measured.clamp(actuator.cmd_low, actuator.cmd_high);
        }
        self.estop = true;
        self.input_seq += 1;
        self.last_input = Some(json!({
            "seq": self.input_seq,
            "channel": "sécurité",
            "source": "garde-fou",
            "intent": "estop",
            "at_s": self.time,
            "motors": self.actuators.iter().map(|actuator| json!({
                "type": "moteur", "id": actuator.name, "value": self.target(actuator),
            })).collect::<Vec<_>>(),
            "count": self.actuators.len(),
        }));
    }

    fn reset(&mut self) {
        if self.data.model().nkey() > 0 {
            let _ = self.data.reset_keyframe(0);
            let key_ctrl = self.data.model().key_ctrl().to_vec();
            for index in 0..self.actuators.len() { self.data.ctrl_mut()[index] = key_ctrl[index]; }
        } else {
            self.data.reset();
        }
        self.data.forward();
        self.targets = self.actuators.iter().map(|actuator| actuator.home).collect();
        self.input_seq = 0;
        self.last_input = None;
        self.estop = false;
        self.force_state = None;
        self.steps = 0;
        self.time = 0.0;
    }

    fn body_frame(&self) -> Value {
        let ffi = self.data.ffi();
        let xpos = unsafe { *ffi.xpos.add(self.root_body * 3 + 2) };
        let xmat = unsafe { ffi.xmat.add(self.root_body * 9) };
        let upright = unsafe { *xmat.add(8) };
        let yaw = unsafe { (*xmat.add(3)).atan2(*xmat.add(0)) }.to_degrees();
        json!({
            "x": unsafe { *ffi.xpos.add(self.root_body * 3) },
            "y": unsafe { *ffi.xpos.add(self.root_body * 3 + 1) },
            "height": xpos,
            "upright": upright,
            "yaw_deg": yaw,
        })
    }

    fn force_payload(&self) -> Value {
        match &self.force_state {
            None => Value::Null,
            Some(force) => json!({
                "body": force.body,
                "body_id": force.body_id,
                "force": force.force,
                "torque": force.torque,
                "duration_s": force.duration,
                "remaining_s": (force.until - self.time).max(0.0),
                "seq": force.seq,
            }),
        }
    }

    fn safety_payload(&self) -> Value {
        let saturated: Vec<String> = self.actuators.iter()
            .filter(|actuator| {
                let ctrl = self.data.ctrl().get(actuator.index).copied().unwrap_or(0.0);
                ctrl >= actuator.ctrl_high * SATURATION_RATIO || ctrl <= actuator.ctrl_low * SATURATION_RATIO
            })
            .map(|actuator| actuator.name.clone())
            .collect();
        json!({
            "limits": "ctrlrange + plages articulaires",
            "estop": self.estop,
            "saturated_now": saturated,
            "rule": "arrêt d'urgence sur ordre explicite ; aucune séquence motrice intégrée",
        })
    }

    fn observe(&self) -> Value {
        let frame = self.body_frame();
        let height = frame["height"].as_f64().unwrap_or(0.0);
        let upright = frame["upright"].as_f64().unwrap_or(0.0);
        let fallen = height < 0.12 || upright < 0.45;
        json!({
            "ok": true,
            "time_s": self.time,
            "steps": self.steps,
            "body": frame,
            "fallen": fallen,
            "qpos": self.data.qpos(),
            "qvel": self.data.qvel(),
            "joint_values": self.actuators.iter().map(|actuator| {
                self.data.qpos().get(actuator.qposadr).copied().unwrap_or(0.0)
            }).collect::<Vec<_>>(),
            "ctrl": self.actuators.iter().map(|actuator| {
                self.data.ctrl().get(actuator.index).copied().unwrap_or(0.0)
            }).collect::<Vec<_>>(),
            "motors": self.actuators.iter().map(|actuator| json!({
                "name": actuator.name,
                "joint": actuator.joint_name,
                "target": self.target(actuator),
                "ctrl": self.data.ctrl().get(actuator.index).copied().unwrap_or(0.0),
                "unit": if actuator.joint_type == JNT_HINGE { "deg" } else { "m" },
            })).collect::<Vec<_>>(),
            "provenance": self.last_input,
            "safety": self.safety_payload(),
        })
    }

    fn state(&self) -> Value {
        let frame = self.body_frame();
        let height = frame["height"].as_f64().unwrap_or(0.0);
        let upright = frame["upright"].as_f64().unwrap_or(0.0);
        let fallen = height < 0.12 || upright < 0.45;
        let joints = self.joints.iter().map(|joint| {
            let value = self.data.qpos().get(joint.qposadr).copied().unwrap_or(0.0);
            json!({
                "name": joint.name,
                "type": if joint.joint_type == JNT_SLIDE { "slide" } else { "hinge" },
                "value": value,
                "angle_deg": if joint.joint_type == JNT_HINGE { Some(value.to_degrees()) } else { None },
                "low": joint.low,
                "high": joint.high,
                "unit": if joint.joint_type == JNT_HINGE { "deg" } else { "m" },
            })
        }).collect::<Vec<_>>();
        let motors = self.actuators.iter().map(|actuator| {
            json!({
                "name": actuator.name,
                "joint": actuator.joint_name,
                "ctrl": self.data.ctrl().get(actuator.index).copied().unwrap_or(0.0),
                "target": self.target(actuator),
                "direct": actuator.direct,
                "position": actuator.position,
                "unit": if actuator.joint_type == JNT_HINGE { "deg" } else { "m" },
            })
        }).collect::<Vec<_>>();
        json!({
            "ok": true,
            "engine": "rust",
            "path": self.path,
            "timestep": self.timestep,
            "qpos": self.data.qpos(),
            "qvel": self.data.qvel(),
            "time_s": self.time,
            "steps": self.steps,
            "mode": if self.estop {
                "sécurité"
            } else {
                match self.last_input.as_ref().and_then(|value| value["source"].as_str()) {
                    Some("manuel") => "manuel",
                    Some("garde-fou") => "sécurité",
                    Some(_) => "matière",
                    None => "idle",
                }
            },
            "fallen": fallen,
            "body": frame,
            "joints": joints,
            "motors": motors,
            "contacts": self.data.ncon(),
            "force": self.force_payload(),
            "provenance": self.last_input,
            "safety": self.safety_payload(),
            "bodies": self.body_names.iter().map(|(id, name)| json!({"id": id, "name": name})).collect::<Vec<_>>(),
            "home_key": if self.data.model().nkey() > 0 { "home" } else { "" },
        })
    }
}

fn handle(state: &mut Option<Sandbox>, command: &Value) -> Value {
    let name = command["cmd"].as_str().unwrap_or("");
    match name {
        "load" => {
            let path = command["path"].as_str().unwrap_or("");
            match Sandbox::new(path) {
                Ok(sandbox) => { let reply = sandbox.state(); *state = Some(sandbox); reply }
                Err(error) => json!({"ok": false, "error": error}),
            }
        }
        "reset" => match state { Some(sandbox) => { sandbox.reset(); sandbox.state() } None => json!({"ok": false, "error": "aucun modèle"}) },
        "step" => match state {
            Some(sandbox) => { let count = command["n"].as_u64().unwrap_or(1) as usize; sandbox.step(count); sandbox.state() }
            None => json!({"ok": false, "error": "aucun modèle"}),
        },
        "observe" => match state { Some(sandbox) => sandbox.observe(), None => json!({"ok": false, "error": "aucun modèle"}) },
        "step_obs" => match state {
            Some(sandbox) => {
                let count = command["n"].as_u64().unwrap_or(1) as usize;
                sandbox.step(count);
                sandbox.observe()
            }
            None => json!({"ok": false, "error": "aucun modèle"}),
        },
        "state" => match state { Some(sandbox) => sandbox.state(), None => json!({"ok": false, "error": "aucun modèle"}) },
        "targets" => match state {
            Some(sandbox) => {
                let source = command["source"].as_str().unwrap_or("");
                let intent = command["intent"].as_str().unwrap_or("");
                match sandbox.named_inputs(&command["motors"], source, intent) {
                    Ok(_) => sandbox.input_ack(),
                    Err(error) => json!({"ok": false, "error": error}),
                }
            }
            None => json!({"ok": false, "error": "aucun modèle"}),
        },
        "command" => match state {
            Some(sandbox) => {
                match sandbox.set_named_target(&command["actuator"], command["value"].as_f64().unwrap_or(f64::NAN)) {
                    Ok((actuator_name, applied)) => {
                        sandbox.input_seq += 1;
                        sandbox.estop = false;
                        sandbox.last_input = Some(json!({
                            "seq": sandbox.input_seq,
                            "channel": "entrée_nommée",
                            "source": "manuel",
                            "intent": "manuel",
                            "at_s": sandbox.time,
                            "motors": [{
                                "type": "moteur",
                                "id": actuator_name,
                                "value": applied,
                            }],
                            "count": 1,
                        }));
                        sandbox.input_ack()
                    }
                    Err(error) => json!({"ok": false, "error": error}),
                }
            }
            None => json!({"ok": false, "error": "aucun modèle"}),
        },
        "estop" => match state {
            Some(sandbox) => { sandbox.freeze_at_measured_pose(); sandbox.state() }
            None => json!({"ok": false, "error": "aucun modèle"}),
        },
        "force" => match state {
            Some(sandbox) => {
                let vector = |name: &str| -> Result<[f64; 3], String> {
                    let Some(values) = command[name].as_array() else { return Ok([0.0; 3]); };
                    if values.len() != 3 { return Err(format!("{name} doit contenir exactement 3 nombres")); }
                    let mut result = [0.0; 3];
                    for (index, value) in values.iter().enumerate() {
                        result[index] = value.as_f64().ok_or_else(|| format!("{name}[{index}] n'est pas un nombre"))?;
                    }
                    Ok(result)
                };
                let parsed = vector("force").and_then(|force| vector("torque").map(|torque| (force, torque)));
                match parsed {
                    Ok((force, torque)) => {
                        let body = command["body"].as_str().unwrap_or("");
                        match sandbox.apply_force(body, force, torque, command["duration_s"].as_f64().unwrap_or(0.5)) {
                            Ok(()) => sandbox.state(), Err(error) => json!({"ok": false, "error": error}),
                        }
                    }
                    Err(error) => json!({"ok": false, "error": error}),
                }
            }
            None => json!({"ok": false, "error": "aucun modèle"}),
        },
        "clear_force" => match state {
            Some(sandbox) => { sandbox.clear_force(); sandbox.state() }
            None => json!({"ok": false, "error": "aucun modèle"}),
        },
        "bench" => match state {
            Some(sandbox) => {
                let count = command["n"].as_u64().unwrap_or(1000) as usize;
                let start = Instant::now();
                sandbox.step(count);
                json!({"ok": true, "engine": "rust", "steps": count, "seconds": start.elapsed().as_secs_f64(), "ms_per_step": start.elapsed().as_secs_f64() * 1000.0 / count as f64, "state": sandbox.state()})
            }
            None => json!({"ok": false, "error": "aucun modèle"}),
        },
        "close" => { *state = None; json!({"ok": true, "closed": true}) }
        _ => json!({"ok": false, "error": format!("commande inconnue : {name}")}),
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.iter().any(|value| value == "--serve") {
        let stdin = io::stdin();
        let mut state: Option<Sandbox> = None;
        for line in stdin.lock().lines() {
            let Ok(line) = line else { break; };
            if line.trim().is_empty() { continue; }
            let reply = match serde_json::from_str::<Value>(&line) {
                Ok(command) => handle(&mut state, &command),
                Err(error) => json!({"ok": false, "error": error.to_string()}),
            };
            println!("{reply}");
            let _ = io::stdout().flush();
        }
        return;
    }

    let path = args.first().cloned().unwrap_or_else(|| "../../data/lab/s46/library/menagerie/unitree_go2/scene.xml".to_string());
    let steps = args.iter().position(|value| value == "--steps")
        .and_then(|index| args.get(index + 1)).and_then(|value| value.parse().ok()).unwrap_or(1);
    let bench = args.iter().any(|value| value == "--bench");
    match Sandbox::new(&path) {
        Ok(mut sandbox) => {
            if bench {
                let start = Instant::now();
                sandbox.step(steps);
                println!("{}", json!({
                    "engine": "rust", "model": path, "steps": steps,
                    "seconds": start.elapsed().as_secs_f64(),
                    "ms_per_step": start.elapsed().as_secs_f64() * 1000.0 / steps as f64,
                    "steps_per_second": steps as f64 / start.elapsed().as_secs_f64(),
                    "state": sandbox.state(),
                }));
            } else {
                sandbox.step(steps);
                println!("{}", sandbox.state());
            }
        }
        Err(error) => {
            eprintln!("sandbox: {error}");
            std::process::exit(2);
        }
    }
}
