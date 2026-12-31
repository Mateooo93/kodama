//! Terminal rasterizer. No dependencies or persistent pointers across frames.
use std::fmt::Write;
use std::slice;

const DOTS: [[u8; 4]; 2] = [[1, 2, 4, 64], [8, 16, 32, 128]];
const BANDS: usize = 72;
mod prism;
type Rgb = [u8; 3];

fn sample(w: usize, p: f64, s: &[f64]) -> f64 {
    let i = p as usize;
    let radius = 71.0 / w as f64;
    let v = s[i] + (s[(i + 1).min(71)] - s[i]) * (p - i as f64);
    if w >= 142 {
        return v;
    }
    let lo = (p - radius).ceil() as usize;
    let hi = ((p + radius).floor() as usize + 1).min(BANDS);
    s[lo..hi].iter().copied().fold(v, f64::max)
}

fn magnitude(w: usize, p: f64, inputs: &[f64], steady: bool) -> f64 {
    let levels = &inputs[..BANDS];
    let tips = &inputs[BANDS..2 * BANDS];
    let attack = inputs[216];
    let strike = inputs[217];
    let reach = inputs[222];
    let mut v = sample(w, p, tips);
    let cue = (attack * (1.0 - p / 22.0).max(0.0)).max(strike * (p / 34.0).min(1.0));
    let front = sample(w, p, levels);
    v += (front - v).max(0.0) * cue * if steady { 0.52 } else { 0.86 };
    // An accent can approach the actual peak, never raise a held bar.
    v += (reach * (front - v).max(0.0)).min(0.08);
    v.clamp(0.0, 1.0)
}

#[derive(Clone, Copy)]
struct Cell {
    glyph: char,
    color: Rgb,
}

struct Frame<'a> {
    width: usize,
    height: usize,
    cells: Vec<Cell>,
    palette: &'a [Rgb],
    columns: Vec<usize>,
}

impl Frame<'_> {
    fn paint(&mut self, x: usize, y: usize, glyph: char, shade: usize, step: usize) {
        let color = self.palette[self.columns[x] + shade.min(100)];
        let color = if step == 32 {
            color
        } else {
            color.map(|v| (v as usize * step / 32) as u8)
        };
        self.cells[y * self.width + x] = Cell { glyph, color };
    }

    fn bars(&mut self, inputs: &[f64], mode: u32) {
        let steady = mode != 0;
        let prism = mode == 12;
        let (pan, signal) = inputs[223 + prism as usize..].split_at(BANDS);
        let accents = &inputs[2 * BANDS..3 * BANDS];
        let [flash, hat, tint, reflection] = inputs[218..222] else {
            unreachable!()
        };
        let w = self.width;
        let mid = self.height / 2;
        let span = (mid - 1) as f64;
        for x in 0..w.div_ceil(2) {
            let p = ((w - 2 * x - 1) * 71) as f64 / w as f64;
            let i = p as usize;
            let v = magnitude(w, p, inputs, steady);
            let bias = (13. * pan[i]).round_ties_even() as i32;
            let height = v * span;
            let tint = if steady {
                tint
            } else {
                17.0 * accents[i] + 5.0 * flash + 8.0 * hat * (i as f64 / 71.0)
            };
            for y in 0..=height.ceil() as usize {
                let coverage = (height - y as f64 + 1.0).min(1.0);
                let step = (32.0 * coverage).round_ties_even() as usize;
                let light = if prism {
                    10.0 + 36.0 * y as f64 / span.max(1.0)
                        + 39.0 * (y as f64 / height.max(1.0)).min(1.0)
                        + tint
                } else {
                    10.0 + 87.0 * y as f64 / span.max(1.0) + tint
                };
                let intensity = light.min(100.0) as usize;
                let glyph = ['░', '▒', '▓'][((3.0 * y as f64 / height.max(1.0)) as usize).min(2)];
                for col in [x, w - 1 - x] {
                    let side = (2 * col + 1).cmp(&w) as i32;
                    let intensity = (intensity as i32 + side * bias).clamp(0, 100) as usize;
                    self.paint(col, mid - y, glyph, intensity, step);
                    if y > 0 {
                        self.paint(
                            col,
                            mid + y,
                            if prism {
                                let drift =
                                    (inputs[223] * 5. + y as f64 * 1.7 + x as f64 * 0.22) as usize;
                                ['─', '╌', '┄', '┈'][drift % 4]
                            } else {
                                ['░', '▒'][y % 2]
                            },
                            intensity / 2 + reflection.clamp(0.0, 22.0) as usize,
                            step,
                        );
                    }
                }
            }
        }
        self.waveform(signal, steady);
    }

    fn waveform(&mut self, signal: &[f64], steady: bool) {
        let mid = self.height / 2;
        let n = 2 * self.width;
        let mut last = None;
        for x in 0..n {
            let offset = if steady {
                let p = (x * (signal.len() - 1)) as f64 / (n - 1) as f64;
                let j = (p as usize).min(signal.len() - 2);
                let value = signal[j] + (signal[j + 1] - signal[j]) * (p - j as f64);
                (1.35 * value).tanh() * mid.min(5) as f64
            } else {
                let i = 2 * (x * 768 / n);
                ((signal[i] + signal[i + 1]) * 0.85).tanh() * mid as f64 * 2.0
            };
            let y = (((4 * mid + 2) as f64 - offset).round_ties_even() as usize)
                .min(4 * self.height - 1);
            let prev = last.unwrap_or(y);
            for row in y.min(prev)..=y.max(prev) {
                let cell = &mut self.cells[row / 4 * self.width + x / 2];
                let prior = if ('⠁'..='⣿').contains(&cell.glyph) {
                    cell.glyph as u32
                } else {
                    0x2800
                };
                cell.glyph = char::from_u32(prior | DOTS[x % 2][row % 4] as u32).unwrap();
                cell.color = [246, 240, 229];
            }
            last = Some(y);
        }
    }

    fn dots(&mut self, data: &[u8]) {
        let n = self.cells.len();
        let (bits, rest) = data.split_at(n);
        let (light, glow) = rest.split_at(n);
        for (i, &mask) in bits.iter().enumerate() {
            if mask == 0 {
                continue;
            }
            let base = light[i].min(100) as usize;
            let shade = base + (100 - base) * glow[i] as usize / 112;
            let glyph = char::from_u32(0x2800 + mask as u32).unwrap();
            self.paint(i % self.width, i / self.width, glyph, shade, 32);
        }
    }

    fn encode(&self) -> String {
        let mut lines = String::with_capacity(self.cells.len() * 6);
        for row in self.cells.chunks(self.width) {
            let mut previous = None;
            for cell in row {
                if cell.glyph != ' ' && previous != Some(cell.color) {
                    let [r, g, b] = cell.color;
                    write!(&mut lines, "\x1b[38;2;{r};{g};{b}m").unwrap();
                    previous = Some(cell.color);
                }
                lines.push(cell.glyph);
            }
            lines.push('\n');
        }
        lines
    }
}

// Caller supplies aligned, non-overlapping arrays valid for this call only.
// Input length is in doubles for bar views and bytes for dot planes.
// Output capacity and palette length are always byte counts.
#[no_mangle]
pub unsafe extern "C" fn kodama_render(
    mode: u32,
    w: usize,
    h: usize,
    input: *const u8,
    len: usize,
    palette: *const u8,
    bytes: usize,
    out: *mut u8,
    capacity: usize,
) -> usize {
    if w == 0
        || h < 2
        || w > 4096
        || h > 4096
        || w * h > 1_000_000
        || input.is_null()
        || palette.is_null()
        || out.is_null()
        || bytes == 0
        || bytes % 303 != 0
        || bytes > 303 * 64
    {
        return 0;
    }
    std::panic::catch_unwind(|| {
        let colors = slice::from_raw_parts(palette.cast::<Rgb>(), bytes / 3);
        if mode == 0x104 && len <= 4096 && input.cast::<f64>().is_aligned() {
            let input = slice::from_raw_parts(input.cast::<f64>(), len);
            let image = prism::encode(w, h, input, colors);
            if image.len() > capacity {
                return 0;
            }
            std::ptr::copy_nonoverlapping(image.as_ptr(), out, image.len());
            return image.len();
        }
        let ramps = bytes / 303;
        let columns = (0..w)
            .map(|x| {
                ((x * (ramps - 1)) as f64 / (w - 1).max(1) as f64).round_ties_even() as usize * 101
            })
            .collect();
        let mut frame = Frame {
            width: w,
            height: h,
            columns,
            cells: vec![
                Cell {
                    glyph: ' ',
                    color: [0; 3]
                };
                w * h
            ],
            palette: colors,
        };
        match mode {
            0 | 4 | 12
                if len
                    >= 223
                        + BANDS
                        + if mode == 0 {
                            1536
                        } else if mode == 12 {
                            3
                        } else {
                            2
                        }
                    && len <= 4096
                    && input.cast::<f64>().is_aligned() =>
            {
                frame.bars(slice::from_raw_parts(input.cast::<f64>(), len), mode)
            }
            1 if len == w * h * 3 => frame.dots(slice::from_raw_parts(input, len)),
            _ => return 0,
        }
        let lines = frame.encode();
        if lines.len() > capacity {
            return 0;
        }
        std::ptr::copy_nonoverlapping(lines.as_ptr(), out, lines.len());
        lines.len()
    })
    .unwrap_or(0)
}
