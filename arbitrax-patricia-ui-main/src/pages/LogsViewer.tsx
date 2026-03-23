import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const LogsViewer = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">System Logs</h1>
      <Card>
        <CardHeader><CardTitle>Log Viewer</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Log viewer coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default LogsViewer;
