// One colour family per lobe; inside a lobe, neighbours differ clearly.
export const LOBE_COLOURS = { RUL: '#58a6e0', RML: '#e8b44a', RLL: '#5dbb93', LUL: '#d98cb3', LLL: '#d9794f' };
export const SEGMENT_COLOURS = {
  'RB1': '#2f7fc1', 'RB2': '#9fd0f2', 'RB3': '#45b3c8',
  'RB4': '#e0a52e', 'RB5': '#f5dd8f',
  'RB6': '#2c8a68', 'RB7': '#c9e38f', 'RB8': '#62c79d', 'RB9': '#8d9c3a', 'RB10': '#aee3d0',
  'LB1+2': '#ad4f8b', 'LB3': '#eaa6cb', 'LB4': '#8f72cc', 'LB5': '#cfc0f2',
  'LB6': '#bf4f2a', 'LB7+8': '#f2a377', 'LB9': '#a5713a', 'LB10': '#f1ccab',
};
export const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
