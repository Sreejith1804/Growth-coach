import { useState } from 'react';
import { Linking, View } from 'react-native';
import { Button, Chip, SegmentedButtons, Switch, Text } from 'react-native-paper';
import { api, Briefing, NewsItem, NewsSource } from '../api';
import { playBase64Wav } from '../audioHelper';
import { Card, EmptyState, PrimaryButton, ScreenContainer, SecondaryButton, Status } from '../components';
import { today, useLoad } from '../hooks';
import { space, theme } from '../theme';

const load = async () => {
  const [briefing, saved, sources] = await Promise.all([
    api<Briefing>('GET', `/news/briefing?day=${today()}`),
    api<NewsItem[]>('GET', '/news/saved'),
    api<NewsSource[]>('GET', '/news/sources'),
  ]);
  return { briefing, saved, sources };
};

export default function News() {
  const { data, run, ...state } = useLoad(load);
  const [tab, setTab] = useState<'today' | 'saved' | 'sources'>('today');
  const [speaking, setSpeaking] = useState(false);

  const readAloud = async () => {
    setSpeaking(true);
    try {
      const res = await api<{ text: string; audio_wav_base64: string | null }>('POST', `/news/briefing/audio?day=${today()}`);
      if (res.audio_wav_base64) await playBase64Wav(res.audio_wav_base64);
    } finally {
      setSpeaking(false);
    }
  };

  const renderItem = (item: NewsItem) => (
    <Card key={item.id} title={item.title}>
      <View style={{ flexDirection: 'row', gap: space.s }}>
        <Chip compact>{item.category.toUpperCase()}</Chip>
        <Chip compact>{item.source}</Chip>
      </View>
      <Text variant="bodyMedium">{item.summary}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: space.s }}>
        <Button mode="outlined" icon="open-in-new" onPress={() => Linking.openURL(item.link)}>
          Read source
        </Button>
        <Button
          mode={item.saved ? 'contained-tonal' : 'text'}
          icon={item.saved ? 'bookmark' : 'bookmark-outline'}
          onPress={() => run(() => api('PATCH', `/news/items/${item.id}/save`, { value: !item.saved }))}
        >
          {item.saved ? 'Saved' : 'Save'}
        </Button>
        <Button
          mode="text"
          icon={item.read ? 'check' : 'check-circle-outline'}
          onPress={() => run(() => api('PATCH', `/news/items/${item.id}/read`, { value: !item.read }))}
        >
          {item.read ? 'Read' : 'Mark read'}
        </Button>
      </View>
    </Card>
  );

  return (
    <ScreenContainer title="News Briefing">
      <SegmentedButtons
        value={tab}
        onValueChange={v => setTab(v as 'today' | 'saved' | 'sources')}
        buttons={[
          { value: 'today', label: 'Today' },
          { value: 'saved', label: 'Saved' },
          { value: 'sources', label: 'Sources' },
        ]}
      />
      <Status {...state} />

      {data && tab === 'today' && (
        <>
          <Card>
            {data.briefing.used_fallback && (
              <Text variant="bodySmall" style={{ color: theme.colors.tertiary }}>
                Feeds could not be reached today — showing yesterday’s briefing.
              </Text>
            )}
            <Text variant="bodyMedium">{data.briefing.generated_text}</Text>
            <View style={{ flexDirection: 'row', gap: space.s }}>
              <PrimaryButton style={{ flex: 1 }} icon="volume-high" loading={speaking} onPress={readAloud}>
                Read aloud
              </PrimaryButton>
              <SecondaryButton onPress={() => run(() => api('POST', `/news/briefing/regenerate?day=${today()}`))}>
                Refresh
              </SecondaryButton>
            </View>
          </Card>

          {data.briefing.items.length ? (
            data.briefing.items.map(renderItem)
          ) : (
            <Card><EmptyState message="No news items available." /></Card>
          )}
        </>
      )}

      {data && tab === 'saved' && (
        data.saved.length ? (
          data.saved.map(renderItem)
        ) : (
          <Card><EmptyState message="No saved articles yet." /></Card>
        )
      )}

      {data && tab === 'sources' && (
        <Card title="RSS Feeds">
          {data.sources.length ? (
            data.sources.map(src => (
              <View
                key={src.id}
                style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingVertical: 6 }}
              >
                <View style={{ flex: 1, paddingRight: space.s }}>
                  <Text variant="titleSmall">{src.name} ({src.category})</Text>
                  <Text variant="bodySmall" style={{ color: theme.colors.onSurfaceVariant }} numberOfLines={1}>
                    {src.feed_url}
                  </Text>
                </View>
                <Switch
                  value={src.enabled}
                  onValueChange={v => run(() => api('PATCH', `/news/sources/${src.id}`, { value: v }))}
                />
              </View>
            ))
          ) : (
            <EmptyState message="No news sources configured." />
          )}
        </Card>
      )}
    </ScreenContainer>
  );
}
