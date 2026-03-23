import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Notifications = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Notifications</h1>
      <Card>
        <CardHeader><CardTitle>Notification Settings</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Notification system coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default Notifications;
