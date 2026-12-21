import { useEffect, useState } from 'react';
import { StatusBar } from 'expo-status-bar';
import { View } from 'react-native';
import { ActivityIndicator, BottomNavigation, PaperProvider } from 'react-native-paper';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { hasSession, setOnSignOut } from './src/api';
import Auth from './src/screens/Auth';
import Home from './src/screens/Home';
import Plan from './src/screens/Plan';
import Timer from './src/screens/Timer';
import { theme } from './src/theme';

const routes = [
  { key: 'home', title: 'Home', focusedIcon: 'home' },
  { key: 'timer', title: 'Timer', focusedIcon: 'timer-outline' },
  { key: 'plan', title: 'Plan', focusedIcon: 'format-list-checks' },
];
const screens = [Home, Timer, Plan];

export default function App() {
  const [signedIn, setSignedIn] = useState<boolean>();
  const [index, setIndex] = useState(0);
  useEffect(() => {
    setOnSignOut(() => setSignedIn(false));
    hasSession().then(setSignedIn, () => setSignedIn(false));
  }, []);
  const Screen = screens[index]; // remounts on tab change, so data is fresh
  return (
    <SafeAreaProvider>
      <PaperProvider theme={theme}>
        <StatusBar style="light" />
        <SafeAreaView edges={['top']} style={{ flex: 1, backgroundColor: theme.colors.background }}>
          {signedIn === undefined ? <ActivityIndicator style={{ flex: 1 }} />
            : !signedIn ? <Auth onDone={() => { setIndex(0); setSignedIn(true); }} />
            : <>
              <View style={{ flex: 1 }}><Screen /></View>
              <BottomNavigation.Bar navigationState={{ index, routes }}
                onTabPress={({ route }) => setIndex(routes.findIndex(r => r.key === route.key))} />
            </>}
        </SafeAreaView>
      </PaperProvider>
    </SafeAreaProvider>
  );
}
