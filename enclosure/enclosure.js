// Case for the NES CPU MIDI synth, styled after the front-loading NES (NES-001) at 72 % size.
// Every size is set here. build.sh runs this and hands the command list to solidcraft-cli.
// Millimetres. Origin: front-left corner of the PCB, x right, y to the rear, z = 0 PCB underside.
// NES proportions come from the dimensions.com drawing (256 x 203 x 88.9 mm) and Commons photos.
const commands = [];
// build.sh puts VARIANT in front: "" (USB-C on the board), "pico-2" or "usb-serial" (module in sockets, so the port sits higher)
const family = f => new Proxy({}, { get: (_, c) => params => commands.push({ command: `${f}.${c}`, params }) });
const solid = family("solid"), sketch = family("sketch"), appearance = family("appearance");

const BW = 160.02, BD = 135.89, PT = 1.6;                 // PCB
const CW = 184, XL = (BW - CW) / 2, XR = XL + CW;         // outside width
const G = -8.6, KNEE = 16.4, SEAM = 24.4, TOP = 55.4;     // table, end of the lower taper, two-tone seam, top
const TAPER = 9.6, DRAFT = 1.6;                           // inward lean of the lower and upper side walls
const T = 2.4, FT = 3.0, FLOOR = G + 2.4;                 // side wall, front wall, floor top
const YF = -5.7, YI = YF + FT;                            // front wall outside and inside
// The chosen board (pico-2) has a rear panel level with the back of the case, and every rear connector ends at its face.
const FLUSH = VARIANT === "pico-2";
const PAN = FLUSH ? 1.5 : 2.0, SLOP = 0.15, RY = BD + (FLUSH ? 0.35 : 2.5), LIP = 1.6;   // rear panel, its clearance, its inner face, outer lip
const YB = RY + PAN + (FLUSH ? 0 : SLOP + LIP);           // back of the case
const HOLES = [[4.5, 4.5], [BW - 4.5, 4.5], [4.5, BD - 4.5], [BW - 4.5, BD - 4.5]];
const STRIPE = [117, 150], INSET = 1.4, FI = 2.0;         // black band, depth of its recess on top and in front
const BLOCK = 22.3;                                       // rear end of the black block and of the door, on top
const LINE_Z = PT + 8.29;                                 // axis of the 1/4 inch jack
const PORT = [133.5, PT + 10], BTN = [23.5, 43.5], BZ = 6.2, POT = [66, 8.1], LEDZ = 3.6, POWER = 11.5;

const BASE = "Base", SHELL = "Top shell", REAR = "Rear panel", PLATE = "Port plate", FS = "Front stripe", RS = "Rear stripe", KNOB = "Volume knob";
const op = (operation, target) => operation === "new" ? { operation, body_name: target } : { operation, targets: [target] };
const box = (a, b, operation, name, target) =>
  solid.box({ corner: a, length: b[0] - a[0], width: b[1] - a[1], height: b[2] - a[2], name, ...op(operation, target) });
const cyl = (base, diameter, height, axis, operation, name, target) =>
  solid.cylinder({ base, diameter, height, axis, name, ...op(operation, target) });
// closed outline in the x-z plane, extruded from y0 to y1; or in the y-z plane, from x0 to x1
const prismY = (pts, y0, y1, operation, name, target) => {
  sketch.create({ plane: { origin: [0, y1, 0], x_dir: [1, 0, 0], y_dir: [0, 0, 1] }, name: name + " outline" });
  sketch.line({ points: pts, closed: true }); sketch.finish({});
  solid.extrude({ sketch: name + " outline", distance: y1 - y0, name, ...op(operation, target) });
};
const prismX = (pts, x0, x1, operation, name, target) => {
  sketch.create({ plane: { origin: [x0, 0, 0], x_dir: [0, 1, 0], y_dir: [0, 0, 1] }, name: name + " outline" });
  sketch.line({ points: pts, closed: true }); sketch.finish({});
  solid.extrude({ sketch: name + " outline", distance: x1 - x0, name, ...op(operation, target) });
};
// section of the lower half, moved inward by d, from height zb to zt
const k = Math.sqrt((KNEE - G) * (KNEE - G) + TAPER * TAPER) / (KNEE - G);
const lower = (d, zb, zt) => {
  const lean = z => TAPER * (1 - (z - G) / (KNEE - G)) + d * k, zk = G + (KNEE - G) * (1 + d * (k - 1) / TAPER);
  return [[XL + lean(zb), zb], [XR - lean(zb), zb], [XR - d, zk], [XR - d, zt], [XL + d, zt], [XL + d, zk]];
};
const upper = (d, zb, zt) => {
  const x = z => d + DRAFT * (z - SEAM) / (TOP - SEAM);
  return [[XL + x(zb), zb], [XR - x(zb), zb], [XR - x(zt), zt], [XL + x(zt), zt]];
};

// ---- Base: dark gray, tapering toward the table
prismY(lower(0, G, SEAM), YF, YB, "new", "Base body", BASE);
prismY(lower(T, FLOOR, SEAM + 1), YI, RY - SLOP - LIP, "cut", "Base cavity", BASE);
prismY(lower(T + 2, FLOOR + 1.5, SEAM + 1), RY - SLOP - LIP - 1, RY, "cut", "Rear panel inner rib", BASE);
const TABS = [[28, 48], [112, 132]];                       // two feet under the flush rear panel, x range
if (FLUSH) {
  prismY(lower(T, FLOOR, SEAM + 1), RY - 0.1, YB + 1, "cut", "Rear panel seat", BASE);
  TABS.forEach(([a, b], i) => prismX([[RY + 0.55, FLOOR + 0.01], [RY - 0.9, FLOOR - 1.44], [RY - 2.6, FLOOR - 1.44], [RY - 2.6, FLOOR + 2], [RY + 0.55, FLOOR + 2]],
    a - 0.3, b + 0.3, "cut", `Rear panel foot pocket ${i + 1}`, BASE));
} else {
  prismY(lower(T, FLOOR, SEAM + 1), RY - SLOP, RY + PAN + SLOP, "cut", "Rear panel slot", BASE);
  prismY(lower(T + 2, FLOOR + 1.5, SEAM + 1), RY + PAN, YB + 1, "cut", "Rear opening", BASE);
}
HOLES.forEach(([x, y], i) => {
  cyl([x, y, FLOOR - 0.5], FLUSH ? 9 : 10, 3.0, "Z", "join", `Standoff foot ${i + 1}`, BASE);
  cyl([x, y, FLOOR - 0.5], 7, 0.5 - FLOOR, "Z", "join", `Standoff ${i + 1}`, BASE);
  cyl([x, y, G], 3.4, -G, "Z", "cut", `Screw clearance ${i + 1}`, BASE);
  cyl([x, y, G], 6.5, 3.0, "Z", "cut", `Screw head ${i + 1}`, BASE);
});
[[24, 18], [BW - 24, 18], [24, BD - 18], [BW - 24, BD - 18]].forEach(([x, y], i) =>
  cyl([x, y, G], 10.5, 0.8, "Z", "cut", `Rubber foot recess ${i + 1}`, BASE));
// control panel on the left, like POWER and RESET
box([POWER - 2, YF - 1, LEDZ - 2], [POWER + 2, YI + 1, LEDZ + 2], "cut", "Power LED window", BASE);
BTN.forEach((x, i) => box([x - 8.15, YF - 1, BZ - 4.15], [x + 8.15, YI + 1, BZ + 4.15], "cut", `Button opening ${i + 1}`, BASE));
cyl([POT[0], YF - 1, POT[1]], 8, FT + 2, "Y", "cut", "Volume shaft hole", BASE);
box([5, YF - 1, -2.4], [82, YF + 0.5, -1.8], "cut", "Control panel line, bottom", BASE);
box([4.4, YF - 1, -2.4], [5, YF + 0.5, SEAM + 1], "cut", "Control panel line, left", BASE);
box([82, YF - 1, -2.4], [82.6, YF + 0.5, SEAM + 1], "cut", "Control panel line, right", BASE);
// recess for the black port plate
box([STRIPE[0], YF - 1, G - 1], [STRIPE[1], YF + FI, SEAM + 1], "cut", "Port plate recess", BASE);

// ---- Port plate: black, MIDI IN where the controller ports are
box([STRIPE[0] + SLOP, YF, G], [STRIPE[1] - SLOP, YF + FI - 0.1, SEAM - SLOP], "new", "Port plate body", PLATE);
for (const t of [BASE, PLATE]) {
  cyl([PORT[0], YF - 1, PORT[1]], 19.5, FT + 2, "Y", "cut", `MIDI DIN opening (${t})`, t);
  [-13, 13].forEach((dx, i) => box([PORT[0] + dx - 1.8, YF - 1, LEDZ - 1.8], [PORT[0] + dx + 1.8, YI + 1, LEDZ + 1.8], "cut", `Port LED window ${i + 1} (${t})`, t));
}

// ---- Rear panel: dark gray, drops in from above
prismY(lower(T + 0.2, FLOOR + SLOP, SEAM - SLOP), RY, RY + PAN, "new", "Rear panel body", REAR);
const USB = { "": [20, 3.25, 11], "pico-2": [21.15, 15.24, 10], "usb-serial": [20, 15.85, 7.8] }[VARIANT];   // port centre x, z and label height
if (FLUSH) {   // close-fitting openings: the connector, not a hole, is what shows
  const [x, z] = USB, w = 5.0, h = 2.3, r = 1.7, n = "USB-C opening";
  box([x - w, RY - 1, z - h + r], [x + w, YB + 1, z + h - r], "cut", n, REAR);
  box([x - w + r, RY - 1, z - h], [x + w - r, YB + 1, z + h], "cut", n, REAR);
  for (const i of [-1, 1]) for (const j of [-1, 1]) cyl([x + i * (w - r), RY - 1, z + j * (h - r)], 2 * r, PAN + 2, "Y", "cut", n, REAR);
  box([66.7, RY - 1, 3.2], [77.7, YB + 1, 11.4], "cut", "MIDI channel switch opening", REAR);
  cyl([106.68, RY - 1, LINE_Z], 11.6, PAN + 2, "Y", "cut", "Line out opening", REAR);
  cyl([143, RY - 1, 4.09], 6.6, PAN + 2, "Y", "cut", "Headphone opening", REAR);
  // a hook along the top catches the shell, two feet sit in the floor: no screws, nothing visible
  prismX([[RY + 0.5, SEAM - 4.3], [RY - 0.95, SEAM - 4.3], [RY - 3.1, SEAM - 2.15], [RY - 4.3, SEAM - 2.15], [RY - 4.3, SEAM - 3.2], [RY, SEAM - 7.5], [RY + 0.5, SEAM - 7.5]], 34, 148, "join", "Rear panel hook", REAR);
  TABS.forEach(([a, b], i) => prismX([[RY + 0.2, FLOOR + SLOP], [RY - 1.05, FLOOR + SLOP - 1.25], [RY - 2.2, FLOOR + SLOP - 1.25], [RY - 2.2, FLOOR + 1.6], [RY + 0.2, FLOOR + 1.6]],
    a, b, "join", `Rear panel foot ${i + 1}`, REAR));
} else {
  box([USB[0] - 6.3, RY - 1, USB[1] - (VARIANT ? 4 : 3.5)], [USB[0] + 6.3, RY + PAN + 1, USB[1] + (VARIANT ? 4 : 3.5)], "cut", "USB plug opening", REAR);
  box([72.14 - 6.3, RY - 1, 5.5], [72.14 + 6.3, RY + PAN + 1, 13], "cut", "MIDI channel switch opening", REAR);
  cyl([143, RY - 1, 4.09], 11, PAN + 2, "Y", "cut", "Audio plug opening", REAR);
}

// ---- Top shell: light gray
prismY(upper(0, SEAM, TOP), YF, YB, "new", "Shell body", SHELL);
prismY(upper(T, SEAM - 1, TOP - 2.6), YI, YB - T, "cut", "Shell cavity", SHELL);
solid.chamfer({ body: SHELL, distance: 0.9, name: "Top edges", tangent_chain: false,
  edges: [[60, YF, TOP], [60, YB, TOP], [XL + DRAFT, 60, TOP], [XR - DRAFT, 60, TOP]] });
// tongues that locate the shell inside the base, sloped so they print without support
const tongue = (w, s) => [[w + s * 0.3, SEAM - 3], [w + s * 1.7, SEAM - 3], [w + s * 1.7, SEAM + 2], [w - s * 0.6, SEAM + 4.3], [w - s * 0.6, SEAM], [w + s * 0.3, SEAM]];
prismX(tongue(YI, 1), 10, 110, "join", "Front tongue", SHELL);
prismY(tongue(XL + T, 1), 14, 122, "join", "Left tongue", SHELL);
prismY(tongue(XR - T, -1), 14, 122, "join", "Right tongue", SHELL);
if (FLUSH) prismX([[RY - 0.3, SEAM - 4], [RY - 0.9, SEAM - 4], [RY - 2.9, SEAM - 2], [RY - 2.9, SEAM + 4], [YB - 1, SEAM + 5.9], [YB - 1, SEAM], [RY - 0.3, SEAM]], 35, 147, "join", "Rear tongue", SHELL);
else prismX([[RY - 2, SEAM - 3], [RY - 0.3, SEAM - 3], [RY - 0.3, SEAM], [YB - 1, SEAM], [YB - 1, SEAM + 4 + YB - 1 - RY + 2], [RY - 2, SEAM + 4]], 20, 140, "join", "Rear tongue", SHELL);
HOLES.forEach(([x, y], i) => {
  const left = x < 80, front = y < 60, zt = TOP - 2;
  box(left ? [XL + 2, y - 1, SEAM + 2] : [x, y - 1, SEAM + 2], left ? [x, y + 1, zt] : [XR - 2, y + 1, zt], "join", `Post web ${i + 1}a`, SHELL);
  box(front ? [x - 1, YI - 1, SEAM + 2] : [x - 1, y, SEAM + 2], front ? [x + 1, y, zt] : [x + 1, YB - 2, zt], "join", `Post web ${i + 1}b`, SHELL);
  cyl([x, y, PT], 8, zt - PT, "Z", "join", `Post ${i + 1}`, SHELL);
  cyl([x, y, PT], 4.0, 5.7, "Z", "cut", `M3 insert pocket ${i + 1}`, SHELL);
  cyl([x, y, PT], 3.4, 9, "Z", "cut", `Screw tip relief ${i + 1}`, SHELL);
});
// cartridge door outline and handle
const DOOR = 9.6, DZ = 31.4, L = 0.8;
box([DOOR, YF - 1, DZ], [STRIPE[0] + 1, YF + 0.6, DZ + L], "cut", "Door line, bottom", SHELL);
box([DOOR, YF - 1, DZ], [DOOR + L, YF + 0.6, TOP + 1], "cut", "Door line, front left", SHELL);
box([DOOR, YF - 1, TOP - 0.6], [DOOR + L, BLOCK, TOP + 1], "cut", "Door line, top left", SHELL);
box([DOOR, BLOCK - L, TOP - 0.6], [STRIPE[0] + 1, BLOCK, TOP + 1], "cut", "Door line, top rear", SHELL);
box([52, YF - 1.4, DZ + L], [73, YF + 0.5, DZ + L + 1.8], "join", "Door handle", SHELL);
solid.chamfer({ body: SHELL, distance: 1.2, name: "Door handle slope", edges: [[62, YF - 1.4, DZ + L + 1.8]] });
// black band recesses and the ribbed grille between them; the ribs over the CPU and flash are open vents
box([STRIPE[0], YF - 1, SEAM - 1], [STRIPE[1], YF + FI, TOP + 1], "cut", "Front stripe recess, front", SHELL);
box([STRIPE[0], YF - 1, TOP - INSET], [STRIPE[1], BLOCK, TOP + 1], "cut", "Front stripe recess, top", SHELL);
box([STRIPE[0], YB - 28, TOP - INSET], [STRIPE[1], YB + 1, TOP + 1], "cut", "Rear stripe recess", SHELL);
for (let i = 0; i < 18; i++) {
  const y = BLOCK + 1.8 + i * 5, vent = y > 45 && y < 112;
  box([STRIPE[0], y, TOP - 1.2], [STRIPE[1], y + 2, TOP + 1], "cut", `Rib groove ${i + 1}`, SHELL);
  if (vent) box([STRIPE[0] + 3, y, TOP - 4], [STRIPE[1] - 3, y + 2, TOP], "cut", `Vent ${i + 1}`, SHELL);
}

// ---- Black stripes, glued into the shell
const sx0 = STRIPE[0] + SLOP, sx1 = STRIPE[1] - SLOP, th = INSET - 0.1, C = 0.9;
prismX([[YF, SEAM + SLOP], [YF + FI - 0.1, SEAM + SLOP], [YF + FI - 0.1, TOP - th], [BLOCK - SLOP, TOP - th], [BLOCK - SLOP, TOP], [YF + C, TOP], [YF, TOP - C]], sx0, sx1, "new", "Front stripe body", FS);
prismX([[YB - 28 + SLOP, TOP - th], [YB, TOP - th], [YB, TOP - C], [YB - C, TOP], [YB - 28 + SLOP, TOP]], sx0, sx1, "new", "Rear stripe body", RS);
box([sx0 - 1, 8, TOP - 0.4], [sx1 + 1, 8.8, TOP + 1], "cut", "Front stripe line", FS);
box([sx0 - 1, YB - 14, TOP - 0.4], [sx1 + 1, YB - 13.2, TOP + 1], "cut", "Rear stripe line", RS);

// ---- Button caps: the flange stays behind the front wall and rests on the switch
["A", "B"].forEach((n, i) => {
  const x = BTN[i], b = "Button " + n;
  box([x - 7.85, YF - 3.5, BZ - 3.85], [x + 7.85, YI + 0.5, BZ + 3.85], "new", `${b} cap`, b);
  box([x - 9.25, YI + 0.1, BZ - 5.2], [x + 9.25, YI + 1.5, BZ + 5.2], "join", `${b} flange`, b);
  solid.chamfer({ body: b, distance: 0.5, name: `${b} edges`, tangent_chain: false,
    edges: [[x, YF - 3.5, BZ - 3.85], [x, YF - 3.5, BZ + 3.85], [x - 7.85, YF - 3.5, BZ], [x + 7.85, YF - 3.5, BZ]] });
});
// ---- Volume knob for a 6 mm shaft
cyl([POT[0], YF - 12.6, POT[1]], 14, 12, "Y", "new", "Knob body", KNOB);
cyl([POT[0], YF - 8.1, POT[1]], 6.1, 8, "Y", "cut", "Knob shaft hole", KNOB);
box([POT[0] - 0.6, YF - 13, POT[1] + 1.5], [POT[0] + 0.6, YF - 12, POT[1] + 8], "cut", "Knob pointer", KNOB);

// ---- Lettering: engraved, with matching red inlays for multi-colour printing or as a paint guide
const letters = (name, target, y, rear, depth, items) => {
  const s = rear ? -1 : 1;
  sketch.create({ plane: { origin: [0, y, 0], x_dir: [s, 0, 0], y_dir: [0, 0, 1] }, name });
  for (const [text, x, z, height, align] of items)
    sketch.text({ text, at: [s * x, z], height, align: align || "center", vertical_align: "middle", font: "Arial", bold: true, letter_spacing: 0.2 });
  sketch.finish({});
  solid.extrude({ sketch: name, distance: depth, direction: "negative", operation: "cut", targets: [target], name: name + " engraving" });
  solid.extrude({ sketch: name, distance: depth, direction: "negative", operation: "new", touching: "one_body", body_name: "Red " + name, name: name + " inlay" });
  appearance.assign({ bodies: ["Red " + name], color: "#c8202c" });
};
letters("title", SHELL, YF, false, 0.6, [["MIDI", 14, 46, 6, "left"], ["ENTERTAINMENT SYSTEM", 14, 38, 3.2, "left"]]);
letters("panel text", BASE, YF, false, 0.6, [["POWER", POWER + 2.2, 14.5, 2.4], ["VOLUME", POT[0], 19.5, 2.4]]);
letters("port text", PLATE, YF, false, 0.6, [["MIDI", PORT[0] - 11.4, -2.6, 2.2], ["STAT", PORT[0] + 11.2, -2.6, 2.2]]);
letters("port title", FS, YF, false, 0.6, [["MIDI IN", PORT[0], 28.5, 3]]);
letters("button A text", "Button A", YF - 3.5, false, 0.6, [["MODE", BTN[0], BZ, 2.6]]);
letters("button B text", "Button B", YF - 3.5, false, 0.6, [["SOUND", BTN[1], BZ, 2.6]]);
letters("rear text", REAR, RY + PAN, true, 0.5, FLUSH
  ? [["USB", USB[0], 9.6, 2.8], ["MIDI CHANNEL", 72.2, -1.9, 2.8], ["LINE OUT", 106.68, -1.9, 2.8], ["PHONES", 143, -1.9, 2.8]]
  : [[VARIANT ? "USB" : "USB 5V", USB[0], USB[2], 2.8], ["MIDI CHANNEL", 72.14, 17.5, 2.8], ["AUDIO", 143, 14, 2.8]]);

// ---- Stand-ins for the parts KiCad has no 3D model for (datasheet envelopes; not printed)
box([PORT[0] - 10, -0.5, PT], [PORT[0] + 10, 15.3, 22.7], "new", "SDS-50J envelope", "standin DIN jack");
box([POT[0] - 4.9, 0.4, PT], [POT[0] + 4.9, 9.6, 13.6], "new", "RK09K body envelope", "standin pot");
cyl([POT[0], -0.4, POT[1]], 7.2, 1, "Y", "join", "RK09K collar", "standin pot");
cyl([POT[0], -12.8, POT[1]], 6, 14, "Y", "join", "RK09K shaft", "standin pot");
if (VARIANT === "pico-2") box([77, BD - 123.5, PT], [102, BD - 98.5, 13], "new", "PLCC socket and chip envelope", "standin UART");
else box([14.5, BD - 50.5, PT], [39, BD - 26, VARIANT ? 9 : 13], "new", "PLCC socket and chip envelope", "standin UART");
if (VARIANT === "pico-2") box([21.15 - 4.475, BD - 5.5, 13.64], [21.15 + 4.475, BD + 1.85, 16.84], "new", "USB-C connector of the RP2350-Plus", "standin USB-C");
if (FLUSH) {   // Neutrik NMJ6HFD2, from its drawing
  box([106.68 - 9.1, BD - 28, PT], [106.68 + 9.1, BD - 7, PT + 15.84], "new", "1/4 inch jack body", "standin line out");
  cyl([106.68, BD - 7, LINE_Z], 11, 8.85, "Y", "join", "1/4 inch jack nose", "standin line out");
  cyl([106.68, BD - 5, LINE_Z], 6.5, 8, "Y", "cut", "1/4 inch jack bore", "standin line out");
  appearance.assign({ bodies: ["standin line out"], color: "#232325" });
}
if (VARIANT === "usb-serial") {   // Adafruit 5335 on 8.5 mm sockets and 2.5 mm header strips
  const zb = PT + 8.5 + 2.54, ye = BD + 1.4;
  box([20 - 8.89, ye - 27.94, zb], [20 + 8.89, ye, zb + 1.6], "new", "USB module board", "standin USB module");
  box([20 - 4.47, ye + 0.89 - 7.35, zb + 1.6], [20 + 4.47, ye + 0.89, zb + 4.8], "join", "USB module connector", "standin USB module");
  appearance.assign({ bodies: ["standin USB module"], color: "#1d3f8f" });
}

for (const [body, color] of [[BASE, "#77777b"], [REAR, "#77777b"], [SHELL, "#d6d5d1"], [PLATE, "#232325"], [FS, "#232325"], [RS, "#232325"],
  ["Button A", "#77777b"], ["Button B", "#77777b"], [KNOB, "#77777b"], ["standin UART", "#232325"], ["standin DIN jack", "#232325"]])
  appearance.assign({ bodies: [body], color });

JSON.stringify({ commands }, null, 1);
