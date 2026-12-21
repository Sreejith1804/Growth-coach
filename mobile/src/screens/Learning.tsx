import { useState } from 'react';
import { View } from 'react-native';
import { Chip, RadioButton, SegmentedButtons, Text } from 'react-native-paper';
import { api, LearningHistoryItem, LessonQuizResponse } from '../api';
import { Card, EmptyState, ListRow, PrimaryButton, ScreenContainer, Status } from '../components';
import { useLoad } from '../hooks';
import { space, theme } from '../theme';

const load = async () => {
  const [todayLesson, history, tracks] = await Promise.all([
    api<LessonQuizResponse>('GET', '/learning/today'),
    api<LearningHistoryItem[]>('GET', '/learning/history'),
    api<{ all_tracks: string[]; enabled_tracks: string[] }>('GET', '/learning/tracks'),
  ]);
  return { todayLesson, history, tracks };
};

export default function Learning() {
  const { data, run, ...state } = useLoad(load);
  const [tab, setTab] = useState<'lesson' | 'history'>('lesson');
  const [answers, setAnswers] = useState<Record<number, number>>({});

  const lesson = data?.todayLesson.lesson;
  const quiz = data?.todayLesson.quiz;

  const toggleTrack = (track: string) => {
    if (!data) return;
    const enabled = data.tracks.enabled_tracks;
    const next = enabled.includes(track) ? enabled.filter(t => t !== track) : [...enabled, track];
    if (next.length === 0) return; // keep at least one track enabled
    run(() => api('PUT', '/learning/tracks', { enabled_tracks: next }));
  };

  return (
    <ScreenContainer title="Learning Rotation">
      <SegmentedButtons
        value={tab}
        onValueChange={v => setTab(v as 'lesson' | 'history')}
        buttons={[
          { value: 'lesson', label: 'Today’s Lesson' },
          { value: 'history', label: 'Topic History' },
        ]}
      />
      <Status {...state} />

      {data && tab === 'lesson' && lesson && quiz && (
        <>
          <Card title="Tracks">
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: space.s }}>
              {data.tracks.all_tracks.map(t => (
                <Chip
                  key={t}
                  selected={data.tracks.enabled_tracks.includes(t)}
                  onPress={() => toggleTrack(t)}
                >
                  {t.replace('_', ' ')}
                </Chip>
              ))}
            </View>
          </Card>

          <Card title={lesson.title}>
            <Chip compact style={{ alignSelf: 'flex-start' }}>{lesson.track.replace('_', ' ')}</Chip>
            <Text variant="bodyLarge" style={{ lineHeight: 24 }}>{lesson.body}</Text>
          </Card>

          <Card title="Quick Quiz">
            {quiz.questions.map((q, qi) => {
              const selected = quiz.answers ? quiz.answers[qi] : answers[qi];
              return (
                <View key={qi} style={{ gap: 4, marginBottom: space.s }}>
                  <Text variant="titleSmall">{qi + 1}. {q.question}</Text>
                  <RadioButton.Group
                    value={selected !== undefined ? String(selected) : ''}
                    onValueChange={v => {
                      if (quiz.score === null) setAnswers(prev => ({ ...prev, [qi]: Number(v) }));
                    }}
                  >
                    {q.options.map((opt, oi) => (
                      <RadioButton.Item key={oi} label={opt} value={String(oi)} disabled={quiz.score !== null} />
                    ))}
                  </RadioButton.Group>
                </View>
              );
            })}

            {quiz.score !== null ? (
              <Text variant="headlineSmall" style={{ color: theme.colors.primary }}>
                Score: {quiz.score}/100
              </Text>
            ) : (
              <PrimaryButton
                disabled={state.loading || quiz.questions.some((_, i) => answers[i] === undefined)}
                onPress={() =>
                  run(() =>
                    api('POST', `/learning/lessons/${lesson.id}/quiz`, {
                      answers: quiz.questions.map((_, i) => answers[i]),
                    }),
                  )
                }
              >
                Submit quiz
              </PrimaryButton>
            )}
          </Card>
        </>
      )}

      {data && tab === 'history' && (
        <Card title="Completed & past topics">
          {data.history.length ? (
            data.history.map(h => (
              <ListRow
                key={h.id}
                title={h.title}
                description={`${h.day} · ${h.track.replace('_', ' ')}`}
                value={h.score !== null ? `${h.score}%` : 'Pending'}
              />
            ))
          ) : (
            <EmptyState message="No lessons yet." />
          )}
        </Card>
      )}
    </ScreenContainer>
  );
}
