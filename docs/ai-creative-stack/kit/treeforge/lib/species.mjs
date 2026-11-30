// Species presets. Lengths in metres, colors sRGB 0..255.
// crown.profile is [height fraction, radius fraction] pairs; crown.clumps groups foliage into rounded masses.
const P = (bright, mid, deep, rib) => ({ bright, mid, deep, rib });

export const SPECIES = {
  hawthorn: {
    title: 'Wind-leaned hawthorn', mode: 'colonize',
    height: 4.9, bole: 1.05, trunkRadius: 0.185, leader: 0.50, lean: [0.34, 0.06], wander: 0.055, flare: 0.55,
    crown: { bottom: 1.30, radius: [2.15, 1.85], shear: [0.42, 0.02], profile: [[0, 0.62], [0.22, 0.95], [0.5, 1], [0.78, 0.78], [1, 0.22]], clumps: 13, clumpRadius: [0.62, 0.92] },
    points: 1500, step: 0.11, influence: 1.1, kill: 0.20, tropism: 0.08, rise: 0.55, jitter: 0.14, sag: 0.012, pipe: 1.9, angle: [25, 85],
    leaf: { shape: 'ovate', serrate: 0.10, perSprig: 24, size: 0.19, card: [0.44, 0.46], spacing: 0.092, reach: 0.46, perSite: 2, up: 0.30, outward: 0.75, twist: 0.8 },
    bark: { style: 'furrow', light: [146, 121, 99], dark: [82, 62, 52], tile: 0.85 },
    seasons: {
      spring: { leaf: P([206, 214, 122], [164, 190, 92], [104, 146, 78], [222, 226, 160]), density: 0.85, blossom: [[250, 238, 232], [243, 207, 206]], blossomShare: 0.42 },
      summer: { leaf: P([186, 196, 104], [142, 164, 84], [92, 126, 76], [206, 212, 134]), density: 1 },
      autumn: { leaf: P([246, 190, 84], [228, 148, 58], [178, 96, 48], [255, 218, 138]), density: 0.92 },
      winter: { leaf: null, density: 0, frost: 0.85 },
    },
  },
  oak: {
    title: 'Broad oak', mode: 'colonize',
    height: 7.2, bole: 1.7, trunkRadius: 0.30, leader: 0.45, lean: [0.06, -0.04], wander: 0.05, flare: 0.65,
    crown: { bottom: 2.0, radius: [3.3, 3.1], shear: [0, 0], profile: [[0, 0.55], [0.22, 0.96], [0.5, 1], [0.8, 0.72], [1, 0.2]], clumps: 17, clumpRadius: [0.85, 1.35] },
    points: 1700, step: 0.15, influence: 1.6, kill: 0.28, tropism: 0.05, rise: 0.45, jitter: 0.16, sag: 0.008, pipe: 1.95, angle: [25, 90],
    leaf: { shape: 'lobed', serrate: 0, perSprig: 20, size: 0.22, card: [0.58, 0.60], spacing: 0.125, reach: 0.6, perSite: 2, up: 0.25, outward: 0.7, twist: 0.8 },
    bark: { style: 'furrow', light: [132, 116, 100], dark: [74, 60, 52], tile: 1.1 },
    seasons: {
      spring: { leaf: P([196, 208, 104], [152, 180, 80], [98, 138, 68], [214, 222, 150]), density: 0.85 },
      summer: { leaf: P([172, 188, 100], [126, 154, 82], [82, 118, 74], [196, 206, 130]), density: 1 },
      autumn: { leaf: P([230, 168, 82], [196, 122, 58], [146, 82, 46], [246, 200, 130]), density: 0.9 },
      winter: { leaf: null, density: 0, frost: 0.85 },
    },
  },
  birch: {
    title: 'Slender birch', mode: 'colonize',
    height: 6.4, bole: 1.5, trunkRadius: 0.105, leader: 0.94, lean: [0.10, 0.10], wander: 0.05, flare: 0.35,
    crown: { bottom: 1.75, radius: [1.35, 1.3], shear: [0.1, 0.08], profile: [[0, 0.55], [0.18, 0.92], [0.42, 1], [0.75, 0.62], [1, 0.10]], clumps: 15, clumpRadius: [0.42, 0.72] },
    points: 1300, step: 0.10, influence: 0.9, kill: 0.185, tropism: 0.12, rise: 0.85, jitter: 0.10, sag: 0.10, pipe: 2.15, angle: [20, 75],
    leaf: { shape: 'birch', serrate: 0.16, perSprig: 24, size: 0.17, card: [0.42, 0.46], spacing: 0.09, reach: 0.52, perSite: 2, up: -0.35, outward: 0.55, twist: 0.9 },
    bark: { style: 'birch', light: [236, 229, 216], dark: [72, 62, 58], tile: 0.9 },
    seasons: {
      spring: { leaf: P([206, 222, 116], [166, 198, 90], [112, 158, 78], [226, 234, 160]), density: 0.8 },
      summer: { leaf: P([192, 208, 112], [148, 178, 92], [100, 140, 80], [214, 224, 146]), density: 1 },
      autumn: { leaf: P([250, 222, 112], [236, 190, 72], [192, 146, 62], [255, 238, 160]), density: 0.85 },
      winter: { leaf: null, density: 0, frost: 0.45 },
    },
  },
  poplar: {
    title: 'Columnar poplar', mode: 'colonize',
    height: 9.0, bole: 1.1, trunkRadius: 0.17, leader: 0.95, lean: [0.03, 0.03], wander: 0.03, flare: 0.4,
    crown: { bottom: 1.2, radius: [0.95, 0.95], shear: [0, 0], profile: [[0, 0.5], [0.15, 0.92], [0.45, 1], [0.8, 0.66], [1, 0.08]], clumps: 18, clumpRadius: [0.40, 0.62] },
    points: 1400, step: 0.12, influence: 0.9, kill: 0.20, tropism: 0.30, rise: 0.9, jitter: 0.08, sag: 0, pipe: 2.0, angle: [12, 60],
    leaf: { shape: 'ovate', serrate: 0.06, perSprig: 24, size: 0.18, card: [0.42, 0.46], spacing: 0.10, reach: 0.5, perSite: 2, up: 0.8, outward: 0.45, twist: 0.8 },
    bark: { style: 'furrow', light: [150, 138, 120], dark: [88, 76, 66], tile: 0.9 },
    seasons: {
      spring: { leaf: P([198, 212, 110], [156, 186, 84], [102, 146, 72], [216, 226, 154]), density: 0.85 },
      summer: { leaf: P([154, 176, 84], [108, 144, 72], [66, 106, 62], [184, 198, 116]), density: 1 },
      autumn: { leaf: P([248, 212, 98], [228, 178, 66], [178, 130, 54], [255, 230, 148]), density: 0.9 },
      winter: { leaf: null, density: 0, frost: 0.45 },
    },
  },
  pine: {
    title: 'Hill pine', mode: 'whorl',
    height: 7.0, bole: 1.2, trunkRadius: 0.17, leader: 1, lean: [0.08, 0.03], wander: 0.04, flare: 0.45,
    crown: { bottom: 1.3, radius: [1.9, 1.9], shear: [0, 0], profile: [[0, 0.9], [0.12, 1], [0.5, 0.62], [0.85, 0.22], [1, 0.02]] },
    whorls: 14, perWhorl: [4, 6], pitch: [98, 48], step: 0.21, sub: 0.36, jitter: 0.10, sag: 0.035, pipe: 2.2, angle: [35, 110],
    leaf: { shape: 'needle', serrate: 0, perSprig: 26, size: 0.36, card: [0.62, 0.72], spacing: 0.19, reach: 1.1, perSite: 2, up: 0.12, outward: 0.35, twist: 0.5 },
    bark: { style: 'plates', light: [164, 112, 84], dark: [88, 58, 48], tile: 0.9 },
    seasons: {
      spring: { leaf: P([160, 180, 112], [114, 148, 98], [70, 110, 86], [186, 198, 134]), density: 1 },
      summer: { leaf: P([140, 164, 106], [98, 134, 96], [60, 100, 82], [170, 184, 126]), density: 1 },
      autumn: { leaf: P([146, 164, 100], [102, 134, 88], [64, 100, 76], [176, 186, 122]), density: 1 },
      winter: { leaf: P([130, 156, 120], [90, 126, 106], [58, 96, 90], [160, 180, 146]), density: 1, frost: 0.8 },
    },
  },
};
export const SEASONS = ['spring', 'summer', 'autumn', 'winter'];

// Default budgets per LOD (triangles) and the canopy overdraw ceiling for LOD0 (mean alpha-tested layers per covered pixel).
export const BUDGET = { lod0: 26000, lod1: 9000, lod2: 2600, impostor: 4, overdraw: 8 };
