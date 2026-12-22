/*
 * Sonido «Shrug» de React Bits (Sound Lab, https://reactbits.dev/tools/sound-lab).
 * Copyright (c) David Haz. Licencia MIT + Commons Clause:
 * https://github.com/DavidHDev/react-bits/blob/main/LICENSE.md
 * Código de terceros: no se edita; se usa desde utils/sounds.js.
 */
const shrug = {
  duration: 0.55,
  seed: 43,
  loudness: -18,
  lowpass: 5500,
  reverb: { mix: 0.12, decay: 0.5, predelay: 0.01, damp: 4500 },
  layers: [
    {
      type: 'tone',
      freq: 659.26,
      at: 0,
      gain: 0,
      partials: [
        [1, 1, 1],
        [2, 0.096, 0.55],
        [3, 0.024, 0.35]
      ],
      env: { attack: 0.006, decay: 0.22, curve: 6 }
    },
    {
      type: 'tone',
      freq: 523.25,
      at: 0.12,
      gain: 0,
      partials: [
        [1, 1, 1],
        [2, 0.096, 0.55],
        [3, 0.024, 0.35]
      ],
      env: { attack: 0.006, decay: 0.32, curve: 6 }
    }
  ]
};

export default shrug;
