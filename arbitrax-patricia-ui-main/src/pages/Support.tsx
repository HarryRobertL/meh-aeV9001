import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Support = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Help & Support</h1>
      <Card>
        <CardHeader><CardTitle>Contact Support</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Support system coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default Support;
