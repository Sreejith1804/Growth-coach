import { useState } from 'react';
import { Text } from 'react-native-paper';
import { api, Session } from '../api';
import { Card, ListRow, PrimaryButton, ScreenContainer, Status, TextField } from '../components';
import { clock, today, useElapsed, useLoad } from '../hooks';

const load = async () => ({
  session: (await api<{ session: Session | null }>('GET', '/time/current')).session,
  week: (await api<{ seconds_by_activity: Record<string, number> }>('GET', `/time/weekly?day=${today()}`)).seconds_by_activity,
});

export default function Timer() {
  const { data, run, ...state } = useLoad(load);
  const [activity, setActivity] = useState('');
  const elapsed = useElapsed(data?.session?.started_at);
  const week = Object.entries(data?.week ?? {});
  return (
    <ScreenContainer title="Timer">
      <Status {...state} />
      {data && <>
        <Card title={data.session?.activity ?? 'What are you working on?'}>
          <Text variant="displayMedium">{elapsed}</Text>
          {!data.session && <TextField label="Activity" value={activity} onChangeText={setActivity} maxLength={60} />}
          <PrimaryButton disabled={state.loading || (!data.session && !activity.trim())}
            onPress={() => run(() => data.session ? api('POST', '/time/stop') : api('POST', '/time/start', { activity }))}>
            {data.session ? 'Clock out' : 'Clock in'}
          </PrimaryButton>
        </Card>
        <Card title="This week">
          {week.length ? week.map(([name, secs]) => <ListRow key={name} title={name} value={clock(secs)} />)
            : <Text>No time logged this week.</Text>}
        </Card>
      </>}
    </ScreenContainer>
  );
}
