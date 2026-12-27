//! 最终之剑 (The Last Sword) - NCLR Horizon wasm mod.
//!
//! Adds all eleven stages of the original The Last Sword You Will Ever Need:
//! ten ranked swords and the final AWESOME sword, using the original mod's
//! textures and handheld item models. Every stage is unbreakable and mines at
//! extreme speed; only the final AWESOME sword calls down damaging lightning
//! at the aimed point on right-click.

use mod_api::{
    ClipBlock, ClipFluid, Hooks, HostSide, InteractionResult, ItemPart, Registrar,
    RegistrationContext, UseItemEvent,
};

struct LastSwordPart;

#[mod_api::horizon_part]
impl ItemPart for LastSwordPart {
    fn use_item(
        &self,
        host: HostSide<'_>,
        _event: &mut UseItemEvent<'_>,
    ) -> Option<InteractionResult> {
        match host {
            HostSide::Client(_) => Some(InteractionResult::Success),
            HostSide::Server(host) => {
                let player = host.player(_event.player)?;
                let entity = player.entity();
                let eye = entity.eye_position(host)?;
                let rot = entity.rotation(host)?;
                let yaw = f64::from(rot[0]).to_radians();
                let pitch = f64::from(rot[1]).to_radians();
                let dir = [
                    -yaw.sin() * pitch.cos(),
                    -pitch.sin(),
                    yaw.cos() * pitch.cos(),
                ];
                let dim = host.dimension().to_owned();
                let level = host.level(&dim)?;
                // 单次轮廓碰撞射线（等价原版准星选取）替代逐点 block_state 采样：
                // 原来最多 125 次跨 wasm 宿主查询，现在 1 次；落点从“首个非空气采样点”
                // 改为真实命中点，未命中时落在射线终点（32 格处）。
                let end = [
                    eye[0] + dir[0] * 32.0,
                    eye[1] + dir[1] * 32.0,
                    eye[2] + dir[2] * 32.0,
                ];
                let target = match level.clip(host, eye, end, ClipBlock::Outline, ClipFluid::None) {
                    Some(hit) if !hit.miss => hit.location,
                    _ => end,
                };
                level.strike_lightning(host, target, false);
                Some(InteractionResult::SuccessServer)
            }
        }
    }
}

#[derive(Default)]
struct LastSwordMod;

#[mod_api::horizon_mod]
impl Hooks for LastSwordMod {
    fn register(&self, r: &mut dyn Registrar, _: &RegistrationContext) {
        let item = r.item_key("lastsword:really_the_last_sword_you_will_ever_need");
        r.item_part(item, LastSwordPart);
    }
}
