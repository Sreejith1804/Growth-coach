import { useState } from 'react';
import { Text } from 'react-native-paper';
import { api } from '../api';
import { Card, ListRow, PrimaryButton, ScreenContainer, Status, TextField } from '../components';
import { getPlan, today, useLoad } from '../hooks';

export default function Plan() {
  const { data: plan, run, ...state } = useLoad(getPlan);
  const [drafts, setDrafts] = useState(['', '', '']);
  const [note, setNote] = useState('');
  const url = `/plans/${today()}`;
  return (
    <ScreenContainer title="Today’s plan">
      <Status {...state} />
      {plan === null && <Card title="Pick three priorities">
        {drafts.map((d, i) => <TextField key={i} label={`Priority ${i + 1}`} value={d} maxLength={120}
          onChangeText={t => setDrafts(drafts.map((x, j) => (j === i ? t : x)))} />)}
        <PrimaryButton disabled={state.loading || drafts.some(d => !d.trim())}
          onPress={() => run(() => api('PUT', url, { priorities: drafts }))}>Save plan</PrimaryButton>
      </Card>}
      {plan && <>
        <Card title="Priorities">
          {plan.priorities.map((p, i) => <ListRow key={i} title={p.text} checked={p.done}
            onPress={() => run(() => api('PATCH', `${url}/priorities/${i}`, { done: !p.done }))} />)}
        </Card>
        <Card title="Night review">
          {plan.score !== null && <Text variant="displaySmall">{plan.score}/100</Text>}
          <TextField label="Short note" value={note} onChangeText={setNote} placeholder={plan.note ?? ''} maxLength={500} multiline />
          <PrimaryButton disabled={state.loading}
            onPress={() => run(() => api('PUT', `${url}/score`, { note: note || plan.note || '' }))}>Score my day</PrimaryButton>
        </Card>
      </>}
    </ScreenContainer>
  );
}
