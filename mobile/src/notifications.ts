import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: true,
    shouldSetBadge: false,
  }),
});

export async function setupLocalNotifications(): Promise<boolean> {
  const { status: existing } = await Notifications.getPermissionsAsync();
  let finalStatus = existing;
  if (existing !== 'granted') {
    const req = await Notifications.requestPermissionsAsync();
    finalStatus = req.status;
  }
  if (finalStatus !== 'granted') return false;

  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('coach-reminders', {
      name: 'Growth Coach Reminders',
      importance: Notifications.AndroidImportance.DEFAULT,
    });
  }

  await Notifications.cancelAllScheduledNotificationsAsync();

  // Morning planning prompt at 08:30 local
  await Notifications.scheduleNotificationAsync({
    content: {
      title: 'Morning Plan',
      body: 'Pick your 3 priorities for today.',
      data: { screen: 'plan' },
    },
    trigger: {
      type: Notifications.SchedulableTriggerInputTypes.DAILY,
      hour: 8,
      minute: 30,
    },
  });

  // Night review prompt at 21:30 local
  await Notifications.scheduleNotificationAsync({
    content: {
      title: 'Night Review',
      body: 'Tick completed priorities and compute your daily score.',
      data: { screen: 'plan' },
    },
    trigger: {
      type: Notifications.SchedulableTriggerInputTypes.DAILY,
      hour: 21,
      minute: 30,
    },
  });

  // Sunday evening Weekly Review prompt (weekday 1 = Sunday in Expo Notifications)
  await Notifications.scheduleNotificationAsync({
    content: {
      title: 'Weekly Review Ready',
      body: 'See how your week went and accept next week’s plan.',
      data: { screen: 'weekly' },
    },
    trigger: {
      type: Notifications.SchedulableTriggerInputTypes.WEEKLY,
      weekday: 1,
      hour: 19,
      minute: 0,
    },
  });

  return true;
}

export function addNotificationTapListener(onNavigate: (screen: string) => void) {
  return Notifications.addNotificationResponseReceivedListener(resp => {
    const screen = resp.notification.request.content.data?.screen;
    if (typeof screen === 'string') onNavigate(screen);
  });
}

const TIMER_REMINDER_KEY = 'active-timer-hourly-reminder';

export async function scheduleHourlyTimerReminder(activityName: string): Promise<void> {
  try {
    await Notifications.cancelScheduledNotificationAsync(TIMER_REMINDER_KEY);
    await Notifications.scheduleNotificationAsync({
      identifier: TIMER_REMINDER_KEY,
      content: {
        title: `Timer still running: ${activityName}`,
        body: 'Check in or stop your timer if you finished.',
        data: { screen: 'timer' },
      },
      trigger: {
        type: Notifications.SchedulableTriggerInputTypes.TIME_INTERVAL,
        seconds: 3600,
        repeats: true,
      },
    });
  } catch {
    // Ignore when notification permission hasn't been granted yet.
  }
}

export async function cancelHourlyTimerReminder(): Promise<void> {
  try {
    await Notifications.cancelScheduledNotificationAsync(TIMER_REMINDER_KEY);
  } catch {
    // Ignore
  }
}
