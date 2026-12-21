import { useState } from 'react';
import { Button, Text } from 'react-native-paper';
import { signOut } from '../api';
import { Card, ListRow, ScreenContainer } from '../components';
import { setupLocalNotifications } from '../notifications';
import { theme } from '../theme';

export default function More({ onOpen }: { onOpen: (screen: string) => void }) {
  const [notifMsg, setNotifMsg] = useState('');

  return (
    <ScreenContainer title="Coach Hub">
      <Card title="Modules">
        <ListRow title="News Briefing" description="India & World summary with read-aloud" onPress={() => onOpen('news')} />
        <ListRow title="Learning Rotation" description="Daily 10-minute topic & quiz" onPress={() => onOpen('learning')} />
        <ListRow title="Money Tracker" description="Expenses, 80% budget alerts & savings goals" onPress={() => onOpen('money')} />
        <ListRow title="Weekly Review" description="Sunday comparison & next week plan" onPress={() => onOpen('weekly')} />
        <ListRow title="Strengths Discovery" description="30-day activity ranking & reflection" onPress={() => onOpen('strengths')} />
      </Card>

      <Card title="Reminders & Account">
        {!!notifMsg && <Text style={{ color: theme.colors.primary }}>{notifMsg}</Text>}
        <Button
          mode="outlined"
          onPress={async () => {
            const ok = await setupLocalNotifications();
            setNotifMsg(ok ? 'Daily & Sunday reminders scheduled.' : 'Notification permission denied.');
          }}
        >
          Schedule local reminders
        </Button>
        <Button mode="contained-tonal" onPress={signOut}>
          Sign out
        </Button>
      </Card>
    </ScreenContainer>
  );
}
