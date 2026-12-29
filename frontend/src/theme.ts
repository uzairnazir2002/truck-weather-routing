import { createTheme } from '@mui/material/styles';

export const INK = '#14323a';

export const theme = createTheme({
  palette: {
    primary: { main: INK },
    background: { default: '#eef2f1', paper: '#ffffff' },
    text: { primary: '#14272c', secondary: '#526469' },
    divider: '#d9e1e0',
  },
  shape: { borderRadius: 8 },
  typography: {
    fontFamily: '"Barlow", system-ui, sans-serif',
    h1: { fontSize: '1.25rem', fontWeight: 700, lineHeight: 1.2 },
    h2: { fontSize: '1rem', fontWeight: 700 },
    button: { textTransform: 'none', fontWeight: 600 },
  },
  components: {
    MuiButton: { defaultProps: { disableElevation: true } },
    MuiTextField: { defaultProps: { size: 'small', fullWidth: true } },
  },
});
