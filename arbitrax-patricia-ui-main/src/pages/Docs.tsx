import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Docs = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Documentation</h1>
      <Card>
        <CardHeader><CardTitle>Platform Documentation</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Documentation coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default Docs;
