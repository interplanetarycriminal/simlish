// The door's behavior, with no rendering. It moves three.js nodes; nothing here is read back as evidence.
// One motion leg is active at a time. The pose is a function of world time, so tick length does not matter.
import { MathUtils } from 'three';

export const ease = (p) => p * p * (3 - 2 * p);

/** Progress at which the eased curve reaches y, by bisection. */
export function unease(y) {
  let lo = 0;
  let hi = 1;
  for (let i = 0; i < 60; i++) {
    const mid = (lo + hi) / 2;
    if (ease(mid) < y) lo = mid; else hi = mid;
  }
  return (lo + hi) / 2;
}

export class Door {
  /** @param parts {hinge, leverPivot} nodes to move  @param world {time} clock in seconds  @param emit (name) => void */
  constructor(parts, world, emit, { openAngle = 90, travel = 1.2, debounce = 0.04, leverAngle = 30 } = {}) {
    Object.assign(this, { parts, world, emit, openAngle, travel, debounce, leverAngle });
    this.state = 'closed';
    this.leg = { from: 0, at: 0, way: 0 };
    this.lastPress = -Infinity;
    this.obstacle = null;
    this.pose(0);
    this.setLever();
  }

  progress(t = this.world.time) {
    return this.leg.from + (this.leg.way * (t - this.leg.at)) / this.travel;
  }

  pose(p) {
    this.p = p;
    this.parts.hinge.rotation.y = MathUtils.degToRad(this.openAngle * ease(p));
  }

  setLever() {
    const up = this.state === 'opening' || this.state === 'open';
    this.parts.leverPivot.rotation.x = MathUtils.degToRad(up ? -this.leverAngle : this.leverAngle);
  }

  go(way, from, at) {
    this.leg = { from, at, way };
    this.state = way > 0 ? 'opening' : 'closing';
    this.setLever();
    this.emit(this.state);
  }

  stop(p, state, event) {
    this.leg = { from: p, at: this.world.time, way: 0 };
    this.state = state;
    this.pose(p);
    this.emit(event);
  }

  update() {
    if (!this.leg.way) return;
    let p = this.progress();
    if (this.obstacle !== null) {
      const { from, at, way } = this.leg;
      const ahead = (this.obstacle - from) * way;
      if (ahead > 0 && (p - this.obstacle) * way >= 0) {
        this.emit('blocked');
        this.go(-way, this.obstacle, at + ahead * this.travel); // the exact contact time, possibly between two ticks
        p = this.progress();
      }
    }
    if (this.leg.way > 0 && p >= 1) this.stop(1, 'open', 'opened');
    else if (this.leg.way < 0 && p <= 0) this.stop(0, 'closed', 'closed');
    else this.pose(p);
  }

  press() {
    const t = this.world.time;
    if (t - this.lastPress < this.debounce) return this.emit('press_ignored');
    this.lastPress = t;
    this.emit('pressed');
    this.update();
    this.go(this.state === 'closed' || this.state === 'closing' ? 1 : -1, this.p, t);
  }

  reset() {
    this.lastPress = -Infinity;
    this.obstacle = null;
    this.leg = { from: 0, at: this.world.time, way: 0 };
    this.state = 'closed';
    this.pose(0);
    this.setLever();
    this.emit('reset');
  }

  obstruct(angleDeg) {
    this.obstacle = angleDeg === null ? null : unease(angleDeg / this.openAngle);
  }
}
