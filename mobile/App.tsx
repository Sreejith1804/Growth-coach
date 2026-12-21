import { useEffect, useState } from 'react';
import { StatusBar } from 'expo-status-bar';
import { View } from 'react-native';
import { ActivityIndicator, Appbar, BottomNavigation, PaperProvider } from 'react-native-paper';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { hasSession, setOnSignOut } from './src/api';
import { addNotificationTapListener, setupLocalNotifications } from './src/notifications';
import Auth from './src/screens/Auth';
import Home from './src/screens/Home';
import Learning from './src/screens/Learning';
import Money from './src/screens/Money';
import More from './src/screens/More';
import News from './src/screens/News';
import Plan from './src/screens/Plan';
import Strengths from './src/screens/Strengths';
import Timer from './src/screens/Timer';
import Tutor from './src/screens/Tutor';
import Weekly from './src/screens/Weekly';
import { theme } from './src/theme';

const routes = [
  { key: 'home', title: 'Home', focusedIcon: 'home' },
  { key: 'timer', title: 'Timer', focusedIcon: 'timer-outline' },
  { key: 'plan', title: 'Plan', focusedIcon: 'format-list-checks' },
  { key: 'tutor', title: 'Tutor', focusedIcon: 'microphone' },
  { key: 'more', title: 'More', focusedIcon: 'apps' },
];

const SUB_TITLES: Record<string, string> = {
  news: 'News Briefing',
  learning: 'Learning Rotation',
  money: 'Money Tracker',
  weekly: 'Weekly Review',
  strengths: 'Strengths Discovery',
};

export default function App() {
  const [signedIn, setSignedIn] = useState<boolean>();
  const [index, setIndex] = useState(0);
  const [subScreen, setSubScreen] = useState<string | null>(null);

  const navigate = (dest: string) => {
    const tabIdx = routes.findIndex(r => r.key === dest);
    if (tabIdx >= 0) {
      setSubScreen(null);
      setIndex(tabIdx);
    } else if (SUB_TITLES[dest]) {
      setSubScreen(dest);
    }
  };

  useEffect(() => {
    setOnSignOut(() => {
      setSubScreen(null);
      setSignedIn(false);
    });
    hasSession().then(setSignedIn, () => setSignedIn(false));
    const sub = addNotificationTapListener(navigate);
    return () => sub.remove();
  }, []);

  useEffect(() => {
    if (signedIn) {
      setupLocalNotifications().catch(() => {});
    }
  }, [signedIn]);

  const renderBody = () => {
    if (subScreen === 'news') return <News />;
    if (subScreen === 'learning') return <Learning />;
    if (subScreen === 'money') return <Money />;
    if (subScreen === 'weekly') return <Weekly />;
    if (subScreen === 'strengths') return <Strengths />;
    const key = routes[index].key;
    if (key === 'home') return <Home onNavigate={navigate} />;
    if (key === 'timer') return <Timer />;
    if (key === 'plan') return <Plan />;
    if (key === 'tutor') return <Tutor />;
    return <More onOpen={navigate} />;
  };

  return (
    <SafeAreaProvider>
      <PaperProvider theme={theme}>
        <StatusBar style="light" />
        <SafeAreaView edges={['top']} style={{ flex: 1, backgroundColor: theme.colors.background }}>
          {signedIn === undefined ? (
            <ActivityIndicator style={{ flex: 1 }} />
          ) : !signedIn ? (
            <Auth onDone={() => { setIndex(0); setSubScreen(null); setSignedIn(true); }} />
          ) : (
            <>
              {subScreen && (
                <Appbar.Header style={{ backgroundColor: theme.colors.surface }}>
                  <Appbar.BackAction onPress={() => setSubScreen(null)} />
                  <Appbar.Content title={SUB_TITLES[subScreen]} />
                </Appbar.Header>
              )}
              <View style={{ flex: 1 }}>{renderBody()}</View>
              <BottomNavigation.Bar
                navigationState={{ index, routes }}
                onTabPress={({ route }) => {
                  setSubScreen(null);
                  setIndex(routes.findIndex(r => r.key === route.key));
                }}
              />
            </>
          )}
        </SafeAreaView>
      </PaperProvider>
    </SafeAreaProvider>
  );
}
