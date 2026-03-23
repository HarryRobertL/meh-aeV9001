import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Security = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Security Settings</h1>
      <Card>
        <CardHeader><CardTitle>Security Configuration</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Security settings coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default Security;
