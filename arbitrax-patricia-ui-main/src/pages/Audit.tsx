import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Audit = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Audit Trail</h1>
      <Card>
        <CardHeader><CardTitle>System Audit</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Audit system coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default Audit;
