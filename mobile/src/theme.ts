import { MD3DarkTheme, configureFonts } from 'react-native-paper';
export const space = { s: 8, m: 16, l: 24 };
export const theme = {
  ...MD3DarkTheme,
  fonts: configureFonts({ config: { fontFamily: 'System' } }), // Material 3 type scale
  colors: { ...MD3DarkTheme.colors, primary: '#4FD1B5', onPrimary: '#06231D',
    background: '#101214', surface: '#181B1F', secondaryContainer: '#1F3B36',
    outline: '#3A4047', onSurfaceVariant: '#A7AFB8' },
};
