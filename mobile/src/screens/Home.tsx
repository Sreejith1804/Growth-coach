import { Text } from 'react-native-paper';
import { api, Session } from '../api';
import { Card, ListRow, ScreenContainer, Status } from '../components';
import { getPlan, useElapsed, useLoad } from '../hooks';

const load = async () => ({
  plan: await getPlan(),
  session: (await api<{ session: Session | null }>('GET', '/time/current')).session,
  streak: (await api<{ streak: number }>('GET', '/plans/streak')).streak,
});

export default function Home() {
  const { data, ...state } = useLoad(load);
  const elapsed = useElapsed(data?.session?.started_at);
  return (
    <ScreenContainer title="Home">
      <Status {...state} />
      {data && <>
        <Card title="Current streak"><Text variant="displaySmall">{data.streak} {data.streak === 1 ? 'day' : 'days'}</Text></Card>
        <Card title={data.session ? data.session.activity : 'No timer running'}>
          <Text variant="displaySmall">{elapsed}</Text>
        </Card>
        <Card title="Today’s priorities">
          {data.plan ? data.plan.priorities.map((p, i) => <ListRow key={i} title={p.text} checked={p.done} />)
            : <Text>Nothing planned yet. Open Plan to pick three.</Text>}
        </Card>
      </>}
    </ScreenContainer>
  );
}
