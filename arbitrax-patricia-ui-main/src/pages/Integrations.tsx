import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Integrations = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Integrations</h1>
      <Card>
        <CardHeader><CardTitle>Third-party Integrations</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Integration management coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default Integrations;
