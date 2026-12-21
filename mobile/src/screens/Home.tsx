import { View } from 'react-native';
import { Button, Text } from 'react-native-paper';
import { api, Session } from '../api';
import { Card, EmptyState, ListRow, ScreenContainer, Status } from '../components';
import { getPlan, today, useElapsed, useLoad } from '../hooks';
import { space } from '../theme';

const load = async () => ({
  plan: await getPlan(),
  session: (await api<{ session: Session | null }>('GET', '/time/current')).session,
  streak: (await api<{ streak: number }>('GET', '/plans/streak')).streak,
});

export default function Home({ onNavigate }: { onNavigate: (dest: string) => void }) {
  const { data, run, ...state } = useLoad(load);
  const elapsed = useElapsed(data?.session?.started_at);

  return (
    <ScreenContainer title="Home">
      <Status {...state} />
      {data && (
        <>
          <Card title="Current streak">
            <Text variant="displaySmall">
              {data.streak} {data.streak === 1 ? 'day' : 'days'}
            </Text>
          </Card>

          <Card title={data.session ? `Running: ${data.session.activity}` : 'No timer running'}>
            <Text variant="displaySmall">{elapsed}</Text>
            <Button mode="outlined" onPress={() => onNavigate('timer')}>
              {data.session ? 'Open Timer' : 'Start Work Session'}
            </Button>
          </Card>

          <Card title="Today’s priorities">
            {data.plan ? (
              data.plan.priorities.map((p, i) => (
                <ListRow
                  key={i}
                  title={p.text}
                  checked={p.done}
                  onPress={() => run(() => api('PATCH', `/plans/${today()}/priorities/${i}`, { done: !p.done }))}
                />
              ))
            ) : (
              <>
                <EmptyState message="Nothing planned yet for today." />
                <Button mode="contained" onPress={() => onNavigate('plan')}>
                  Set Morning Priorities
                </Button>
              </>
            )}
          </Card>

          <Card title="Daily Coach">
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: space.s }}>
              <Button mode="outlined" onPress={() => onNavigate('news')}>News</Button>
              <Button mode="outlined" onPress={() => onNavigate('learning')}>Lesson</Button>
              <Button mode="outlined" onPress={() => onNavigate('money')}>Money</Button>
              <Button mode="outlined" onPress={() => onNavigate('weekly')}>Weekly Review</Button>
              <Button mode="outlined" onPress={() => onNavigate('strengths')}>Strengths</Button>
            </View>
          </Card>
        </>
      )}
    </ScreenContainer>
  );
}
