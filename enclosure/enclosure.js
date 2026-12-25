// Enclosure for the NES CPU MIDI synth: every size is set here.
// build.sh runs this and hands the resulting command list to solidcraft-cli.
// Millimetres. Origin: front-left corner of the PCB, x right, y to the rear, z=0 PCB underside.
const commands = [];
const family = f => new Proxy({}, { get: (_, c) => params => commands.push({ command: `${f}.${c}`, params }) });
const solid = family("solid"), sketch = family("sketch"), appearance = family("appearance");

const BW = 160.02, BD = 116.078, PT = 1.6;          // PCB
const T = 2.4, GAP = 1.0;                            // case wall, PCB side gap
const FZ = -6, LZ = 24.2;                            // floor top, lid underside
const PAN = 2.0, SLOP = 0.15, GD = 1.2, LIP = 1.6;   // panel, groove clearance per side, groove depth, outer lip
const FY = -0.7, RY = BD + 0.7;                      // inner faces of the front and rear panels
const X0 = -GAP - T, X1 = BW + GAP + T;              // outside of the side walls
const Y0 = FY - PAN - SLOP - LIP, Y1 = RY + PAN + SLOP + LIP;
const HOLES = [[4.5, 4.5], [BW - 4.5, 4.5], [4.5, BD - 4.5], [BW - 4.5, BD - 4.5]];

const box = (a, b, operation, name, target) =>
  solid.box({ corner: a, length: b[0] - a[0], width: b[1] - a[1], height: b[2] - a[2], operation, name,
    ...(operation === "new" ? { body_name: target } : { targets: [target] }) });
const cyl = (base, diameter, height, axis, operation, name, target) =>
  solid.cylinder({ base, diameter, height, axis, operation, name,
    ...(operation === "new" ? { body_name: target } : { targets: [target] }) });

// ---- Base: floor, side walls, standoffs, panel grooves
box([X0, Y0, FZ - T], [X1, Y1, FZ], "new", "Floor", "Base");
box([X0, Y0, FZ - T], [X0 + T, Y1, LZ], "join", "Left wall", "Base");
box([X1 - T, Y0, FZ - T], [X1, Y1, LZ], "join", "Right wall", "Base");
box([-GAP, FY - PAN - SLOP, FZ - GD], [BW + GAP, FY + SLOP, FZ], "cut", "Front floor groove", "Base");
box([-GAP, RY - SLOP, FZ - GD], [BW + GAP, RY + PAN + SLOP, FZ], "cut", "Rear floor groove", "Base");
HOLES.forEach(([x, y], i) => {
  cyl([x, y, FZ - 0.5], 10, 3.0, "Z", "join", `Standoff foot ${i + 1}`, "Base");
  cyl([x, y, FZ - 0.5], 7, 0.5 - FZ, "Z", "join", `Standoff ${i + 1}`, "Base");
  cyl([x, y, FZ - T], 3.4, T - FZ, "Z", "cut", `Screw clearance ${i + 1}`, "Base");
  cyl([x, y, FZ - T], 6.5, 3.0, "Z", "cut", `Screw head ${i + 1}`, "Base");
});
[[20, 16], [BW - 20, 16], [20, BD - 16], [BW - 20, BD - 16]].forEach(([x, y], i) =>
  cyl([x, y, FZ - T], 10.5, 0.8, "Z", "cut", `Rubber foot recess ${i + 1}`, "Base"));

// ---- Lid: plate, panel grooves, alignment skirts, screw posts, vents
box([X0, Y0, LZ], [X1, Y1, LZ + T], "new", "Lid plate", "Lid");
box([-GAP, FY - PAN - SLOP, LZ], [BW + GAP, FY + SLOP, LZ + GD], "cut", "Front lid groove", "Lid");
box([-GAP, RY - SLOP, LZ], [BW + GAP, RY + PAN + SLOP, LZ + GD], "cut", "Rear lid groove", "Lid");
box([-GAP + 0.3, 12, LZ - 4], [-GAP + 1.9, BD - 12, LZ + 0.5], "join", "Left skirt", "Lid");
box([BW + GAP - 1.9, 12, LZ - 4], [BW + GAP - 0.3, BD - 12, LZ + 0.5], "join", "Right skirt", "Lid");
HOLES.forEach(([x, y], i) => {
  cyl([x, y, PT], 7, LZ - PT + 0.5, "Z", "join", `Lid post ${i + 1}`, "Lid");
  cyl([x, y, PT], 4.0, 5.7, "Z", "cut", `M3 insert pocket ${i + 1}`, "Lid");
  cyl([x, y, PT], 3.4, 9, "Z", "cut", `Screw tip relief ${i + 1}`, "Lid");
});
for (let i = 0; i < 8; i++)
  box([117, 45 + i * 6, LZ - 1], [145, 47.4 + i * 6, LZ + T + 1], "cut", `CPU vent ${i + 1}`, "Lid");

// ---- Panels
const PZ0 = FZ - GD + SLOP, PZ1 = LZ + GD - SLOP;
box([-GAP + 0.2, FY - PAN, PZ0], [BW + GAP - 0.2, FY, PZ1], "new", "Front panel plate", "Front panel");
box([-GAP + 0.2, RY, PZ0], [BW + GAP - 0.2, RY + PAN, PZ1], "new", "Rear panel plate", "Rear panel");
const F = "Front panel", R = "Rear panel";
const LED = [13.27, 23.27, 33.27], BTN = [51.75, 69.75], POT = [119.5, 8.1], JACK = [145, 4.09];
LED.forEach((x, i) => cyl([x, FY - PAN - 1, 3.6], 3.4, PAN + 2, "Y", "cut", `LED hole ${i + 1}`, F));
BTN.forEach((x, i) => cyl([x, FY - PAN - 1, 5.25], 4.4, PAN + 2, "Y", "cut", `Button hole ${i + 1}`, F));
cyl([POT[0], FY - PAN - 1, POT[1]], 7.4, PAN + 2, "Y", "cut", "Volume shaft hole", F);
cyl([JACK[0], FY - PAN - 1, JACK[1]], 6.6, PAN + 2, "Y", "cut", "Audio jack hole", F);
cyl([JACK[0], FY - PAN - 1, JACK[1]], 11, 2, "Y", "cut", "Audio plug recess", F);
box([20 - 6.3, RY - 1, 3.25 - 3.5], [20 + 6.3, RY + PAN + 1, 3.25 + 3.5], "cut", "USB-C plug opening", R);
cyl([52, RY - 1, PT + 10], 19, PAN + 2, "Y", "cut", "MIDI DIN opening", R);
box([72.14 - 6.3, RY - 1, 6], [72.14 + 6.3, RY + PAN + 1, 12.6], "cut", "MIDI channel switch opening", R);

// ---- Engraved labels, 0.5 deep
const labels = (front, items) => {
  const s = front ? 1 : -1, name = front ? "Front labels" : "Rear labels";
  sketch.create({ plane: { origin: [0, front ? FY - PAN : RY + PAN, 0], x_dir: [s, 0, 0], y_dir: [0, 0, 1] }, name });
  for (const [text, x, z, height] of items)
    sketch.text({ text, at: [s * x, z], height, align: "center", vertical_align: "middle", font: "Arial", bold: true, letter_spacing: 0.2 });
  sketch.finish({});
  solid.extrude({ sketch: name, distance: 0.5, direction: "negative", operation: "cut", targets: [front ? F : R], name: name + " engraving" });
};
labels(true, [["MIDI", LED[0], 8.6, 2.4], ["STAT", LED[1], 8.6, 2.4], ["PWR", LED[2], 8.6, 2.4], ["A", BTN[0], 11, 3.5], ["B", BTN[1], 11, 3.5],
  ["VOLUME", POT[0], 17.5, 3], ["AUDIO", JACK[0], 13, 3], ["2A03 MIDI SYNTH", 60, 18.5, 5]]);
labels(false, [["USB 5V", 20, 10.5, 3], ["MIDI IN", 34, 16.5, 3], ["MIDI CH", 72.14, 16.5, 3]]);

// ---- Soften the four outside vertical corners
solid.fillet({ edges: [[X0, Y0, 0], [X1, Y0, 0], [X0, Y1, 0], [X1, Y1, 0]], radius: 1.5, name: "Base corners" });
solid.fillet({ edges: [[X0, Y0, LZ + 1], [X1, Y0, LZ + 1], [X0, Y1, LZ + 1], [X1, Y1, LZ + 1]], radius: 1.5, name: "Lid corners" });

// ---- Stand-ins for the parts KiCad has no 3D model for (datasheet envelopes; not printed)
box([42, BD - 15.3, PT], [62, BD + 0.5, 22.7], "new", "SDS-50J envelope", "standin DIN jack");
box([114.6, 0.4, PT], [124.4, 9.6, 13.6], "new", "RK09K body envelope", "standin pot");
cyl([119.5, -0.4, 8.1], 7.2, 1, "Y", "join", "RK09K collar", "standin pot");
cyl([119.5, -12.8, 8.1], 6, 14, "Y", "join", "RK09K shaft", "standin pot");

for (const [body, color] of [["Base", "#3b3d42"], ["Lid", "#c9c7c2"], [F, "#b0252a"], [R, "#b0252a"]])
  appearance.assign({ bodies: [body], color });

JSON.stringify({ commands }, null, 1);
