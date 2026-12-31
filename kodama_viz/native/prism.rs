//! Prism for Sixel terminals. Draw in six-pixel strips so the waveform
//! and the tips can move at pixel resolution without a full RGB framebuffer.
use super::{magnitude, sample, Rgb, BANDS};
use std::fmt::Write;

const SHADES: usize = 88;
const WHITE: usize = SHADES * 11;
const DEPTH: usize = 6;

fn palette(out: &mut String, colors: &[Rgb]) {
    for (ramp, ink) in colors.chunks_exact(101).enumerate() {
        for n in 0..SHADES {
            let (index, light) = match n {
                0..=39 => (n * 100 / 39, 1.0),
                40..=71 => (15 + (n - 40) * 56 / 31, 0.12 + 0.74 * (n - 40) as f64 / 31.),
                _ => (75, 0.08 + 0.90 * (n - 72) as f64 / 15.),
            };
            let [r, g, b] = ink[index].map(|v| (v as f64 * light * 100. / 255.).round() as u8);
            write!(out, "#{};2;{r};{g};{b}", ramp * SHADES + n).unwrap();
        }
    }
    write!(out, "#{WHITE};2;96;94;90").unwrap();
}

// Skip transparent pixels. Each new layer starts at the left of the band.
struct Strip<'a> {
    out: &'a mut String,
    end: usize,
    color: usize,
}
impl Strip<'_> {
    fn run(&mut self, x: usize, len: usize, mask: u8, color: usize) {
        if mask == 0 {
            return;
        }
        if x < self.end {
            self.out.push('$');
            self.end = 0;
        }
        let gap = x - self.end;
        if gap >= 4 {
            write!(self.out, "!{gap}?").unwrap();
        } else {
            self.out.push_str(&"???"[..gap]);
        }
        if color != self.color {
            write!(self.out, "#{color}").unwrap();
            self.color = color;
        }
        for _ in 0..len {
            self.out.push((63 + mask) as char);
        }
        self.end = x + len;
    }
}

fn mask(row: usize, start: usize, end: usize) -> u8 {
    let a = start.saturating_sub(row).min(6);
    let b = end.saturating_sub(row).min(6);
    ((1u8 << b) - 1) & !((1u8 << a) - 1)
}

struct Bar {
    top: usize,
    shade: usize,
    accent: f64,
    bias: f64,
    energy: f64,
    past: [f64; DEPTH + 1],
}

pub(super) fn encode(w: usize, h: usize, input: &[f64], colors: &[Rgb]) -> String {
    // The usual 223 spectrum and bar values, seven display controls,
    // stereo pan, six 72-band spectra, zero or more peak tuples, then the trace.
    const HISTORY: usize = 230 + BANDS;
    const PEAKS: usize = HISTORY + DEPTH * BANDS;
    if input.len() < PEAKS + 2 || colors.len() > 11 * 101 {
        return String::new();
    }
    let cw = input[223] as usize;
    let ch = input[224] as usize;
    if !(5..=11).contains(&cw) || !(10..=25).contains(&ch) || h < 8 || w * h > 16000 {
        return String::new();
    }
    let (flow, tension, release) = (input[225], input[226], input[227]);
    let count = input[229] as usize;
    if count > 12 || input.len() < PEAKS + 4 * count + 2 {
        return String::new();
    }
    let (peaks, trace) = input[PEAKS..].split_at(4 * count);
    let width = w * cw;
    let height = h * ch / 6 * 6;
    let mid = height / 2;
    let span = (mid - ch) as f64;
    let mut out = String::with_capacity(w * h * 14);
    write!(out, "\x1bP7;1q\"1;1;{width};{height}").unwrap();
    palette(&mut out, colors);

    let bars: Vec<_> = (0..w)
        .map(|x| {
            let p = (w as isize - 2 * x as isize - 1).unsigned_abs() as f64 * 71. / w as f64;
            let energy = magnitude(w, p, input, true);
            let shade = (x as f64 * (colors.len() / 101 - 1) as f64 / (w - 1).max(1) as f64).round()
                as usize
                * SHADES;
            let top = mid - (span * energy).round() as usize;
            let accent = sample(w, p, &input[144..216]);
            let past = std::array::from_fn(|k| {
                if k == 0 {
                    energy
                } else {
                    let j = HISTORY + (k - 1) * BANDS;
                    sample(w, p, &input[j..j + BANDS])
                }
            });
            Bar {
                top,
                shade,
                accent,
                bias: (2 * x + 1).cmp(&w) as i32 as f64 * input[230 + p as usize],
                energy,
                past,
            }
        })
        .collect();
    let line: Vec<_> = (0..width)
        .map(|x| {
            let p = (x * (trace.len() - 1)) as f64 / (width - 1) as f64;
            let j = (p as usize).min(trace.len() - 2);
            let v = trace[j] + (trace[j + 1] - trace[j]) * (p - j as f64);
            (mid as f64 - (v * 1.35).tanh() * ch as f64 * 1.25).round() as usize
        })
        .collect();
    let bottom = *line.iter().max().unwrap() + 1;
    let ceiling = *line.iter().min().unwrap();
    let gap = (cw / 4).max(1);
    // A few motes separate from receding notes. Their position, velocity
    // and lifetime come from the captured crest, never a random frame.
    let mut glints = vec![vec![]; height / 6];
    for note in peaks.chunks_exact(4) {
        let age = (note[0] / 0.84).clamp(0., 1.);
        let power = note[3];
        let fade = power * (1. - age).powi(2);
        let distance = (0.18 + 0.23 * power + 0.12 * input[228]) * (2. * age - age * age);
        for side in [-1., 1.] {
            for j in 0..3 {
                let t = j as f64;
                let drift = age * (0.026 * (note[1] * 2.7 + t * 2.).sin() + 0.014 * age);
                let px = (width as f64 * (0.5 + side * (note[1] / 142. + drift))) as usize;
                if px + 2 >= width {
                    continue;
                }
                let bar = &bars[px / cw];
                let py = mid as f64 - span * (note[2] + distance * (1. - 0.16 * t));
                if py < 0. || py + 3. >= bar.top as f64 {
                    continue;
                }
                let y = py as usize;
                let light = (fade.sqrt() * (16. - 4. * t)).min(15.) as usize;
                if light == 0 {
                    continue;
                }
                let size = if j == 0 { 2 } else { 1 };
                for k in y..y + size {
                    glints[k / 6].push((px, size, 1 << (k % 6), bar.shade + 72 + light));
                }
            }
        }
    }
    let mut last = 0;
    for row in (0..height).step_by(6) {
        let start = out.len();
        let mut strip = Strip {
            out: &mut out,
            end: 0,
            color: usize::MAX,
        };
        if row < mid {
            for &(x, size, bits, ink) in &glints[row / 6] {
                strip.run(x, size, bits, ink);
            }
            for (x, b) in bars.iter().enumerate() {
                if b.energy < 0.01 {
                    continue;
                }
                let dist = mid as f64 - (row + 3) as f64;
                let frac = (dist / (mid - b.top).max(ch) as f64).clamp(0., 1.);
                let light = (0.12
                    + 0.55 * frac
                    + 0.26 * dist / span
                    + 0.08 * b.accent
                    + 0.08 * tension
                    + 0.13 * b.bias)
                    * (b.energy * 7.).min(1.);
                let ink = b.shade + (light * 39.).round().clamp(0., 39.) as usize;
                strip.run(
                    x * cw,
                    cw - gap,
                    mask(row, b.top, (mid - 3).min(line[x * cw + cw / 2] - 2)),
                    ink,
                );
            }
            // Fine luminous rim at the real peak.
            for (x, b) in bars.iter().enumerate() {
                if b.energy > 0.02 {
                    strip.run(
                        x * cw,
                        cw - gap,
                        mask(
                            row,
                            b.top,
                            (b.top + 2).min(mid - 3).min(line[x * cw + cw / 2] - 2),
                        ),
                        b.shade + (b.energy * 210.).min(38.) as usize,
                    );
                }
            }
        }
        if row + 6 > mid + 3 {
            let d = (row + 3).saturating_sub(mid) as f64;
            let depth = d / span;
            let time = (depth * 9.).clamp(0., DEPTH as f64 - 0.001);
            let tap = time as usize;
            let blend = time - tap as f64;
            let wave = (row as f64 * 1.71 + flow * 2.7).sin();
            let shift = ((wave + 0.65 * (d * 0.52 - flow * 3.1).cos()) * cw as f64 * depth * 1.5)
                .round() as isize;
            let bits = mask(row, mid + 4, height)
                & if (row / 6) % 3 == 0 {
                    0b001011
                } else {
                    0b011101
                };
            for (x, b) in bars.iter().enumerate() {
                let old = b.past[tap] * (1. - blend) + b.past[tap + 1] * blend;
                let energy = b.energy * 0.28 + old * 0.72;
                if depth > energy + 0.02 || energy < 0.01 {
                    continue;
                }
                let f = (1. - depth / energy).clamp(0., 1.);
                let ripple = (x as f64 * 0.29 + d * 0.19 + flow * 2.).sin();
                let l = f.sqrt()
                    * (0.66 + 0.12 * wave + 0.17 * ripple + 0.24 * release + 0.11 * b.bias);
                let px = (x * cw) as isize + shift;
                if px >= 0 && px as usize + cw <= width {
                    strip.run(
                        px as usize,
                        cw,
                        bits & mask(row, line[px as usize + cw / 2] + 3, height),
                        b.shade + 40 + (l * 31.).clamp(0., 31.) as usize,
                    );
                }
            }
        }
        if row <= bottom && row + 6 > ceiling {
            for (x, &y) in line.iter().enumerate() {
                let prev = line[x.saturating_sub(1)];
                strip.run(x, 1, mask(row, y.min(prev), y.max(prev) + 1), WHITE);
            }
        }
        if out.len() > start {
            // Advance over blank bands once, preserving the outer margins.
            if row > last {
                out.insert_str(start, &"-".repeat((row - last) / 6));
            }
            last = row;
        }
    }
    out.push_str("\x1b\\");
    out
}
