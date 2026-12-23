import { Boss } from '../boss.js';
import { group } from '../util.js';
import { attach } from '../models.js';

// ラプター: 空を飛び回る猛禽型。いまは図鑑で見るための組み立てだけで、戦いの動きと部位はまだ無い。
export const RAPTOR_INFO = {
  id: 'raptor',
  name: 'ラプター',
  title: '猛禽型 高速空戦機',
  color: '#ff6a55',
  blurb: '両翼の推進器で空を飛び回り、獲物をいたぶる狩人。急降下して鉤爪でつかみかかり、刃のような羽根をミサイルとして撃ち出す。翼の推進器を壊せば墜落し、背中の炉心に手が届く。（図鑑のみ。戦闘は準備中）',
};

// 組み上げた姿での関節の位置（blender/raptor.py の js_consts() の値。左の部品。右は x を反転）
const J = {
  body: [0.000, 12.700, 0.000],
  head: [0.000, 14.220, 2.700],
  cradle: [0.000, 15.700, -2.300],
  core: [0.000, 16.960, -2.440],
  tail: [0.000, 10.100, -1.800],
  arm: [2.400, 14.500, -0.100],
  fore: [5.360, 16.460, -0.100],
  thruster: [7.060, 16.240, -0.100],
  fan1: [7.060, 16.240, -0.100],
  fan2: [7.060, 16.240, -0.100],
  fan3: [7.060, 16.240, -0.100],
  thigh: [2.800, 10.100, -0.100],
  shin: [3.380, 5.340, -1.320],
  foot: [3.960, 2.580, -0.340],
  toeF: [4.580, 1.500, 0.440],
  toeO: [5.000, 1.500, 0.040],
  toeI: [4.120, 1.500, 0.040],
  toeB: [4.520, 1.500, -0.800],
};
// 部品と親。左右にある部品は名前の後ろに _L / _R が付く
const MID = [['body', null], ['head', 'body'], ['cradle', 'body'], ['core', 'body'], ['tail', 'body']];
const PAIR = [
  ['arm', 'body'], ['fore', 'arm'], ['thruster', 'fore'], ['fan1', 'fore'], ['fan2', 'fore'], ['fan3', 'fore'],
  ['thigh', 'body'], ['shin', 'thigh'], ['foot', 'shin'], ['toeF', 'foot'], ['toeO', 'foot'], ['toeI', 'foot'], ['toeB', 'foot'],
];

export class Raptor extends Boss {
  constructor(G) {
    super(G, { name: 'ラプター', height: 23, radioColor: '#ff6a55' });
    this.build();
  }

  build() {
    const j = this.joints = {};
    const add = (name, parent, side) => {
      const at = J[name], from = parent ? J[parent] : [0, 0, 0], s = side === '_R' ? -1 : 1;
      const p = parent ? j[parent + side] ?? j[parent] : this.root;
      const g = j[name + side] = group(p, s * (at[0] - from[0]), at[1] - from[1], at[2] - from[2]);
      attach(g, 'rap_' + name + side);
    };
    for (const [n, p] of MID) add(n, p, '');
    for (const s of ['_L', '_R']) for (const [n, p] of PAIR) add(n, p, s);
  }

  // 立ち姿。翼と頭と尾がわずかに揺れる
  think() {
    const t = this.G.time, j = this.joints;
    const sway = Math.sin(t * 1.3) * 0.018;
    j.arm_L.rotation.z = sway;
    j.arm_R.rotation.z = -sway;
    j.head.rotation.x = Math.sin(t * 0.9) * 0.02;
    j.tail.rotation.x = Math.sin(t * 1.1 + 1) * 0.015;
  }
}
