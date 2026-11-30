// The sound door and the planted defects. Each defect is one small, plausible mistake.
import { Door } from './door.mjs';

/** Every reopening subscribes the "opened" handler again and never unsubscribes. */
class DoubleEventDoor extends Door {
  constructor(parts, world, emit, options) {
    let listeners = 0;
    super(parts, world, (name) => {
      if (name === 'opening') listeners++;
      for (let i = 0; i < (name === 'opened' ? Math.max(1, listeners) : 1); i++) emit(name);
    }, options);
  }
}

/** Reset puts the panel back but leaves it moving. */
class ResetVelocityDoor extends Door {
  reset() {
    const { way } = this.leg;
    super.reset();
    this.leg.way = way;
  }
}

export const VARIANTS = {
  threejs: { Door },
  'threejs-open85': { Door, options: { openAngle: 85 } },
  'threejs-double-event': { Door: DoubleEventDoor },
  'threejs-reset-velocity': { Door: ResetVelocityDoor },
  // The panel turns about its own center line. Its angle is right and its place is wrong.
  'threejs-center-pivot': { Door, scene: { hingeOffset: 0.45 } },
};
