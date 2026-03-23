import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const InvestorDocs = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Investor Documentation</h1>
      <Card>
        <CardHeader><CardTitle>Investment Materials</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Investor documentation coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default InvestorDocs;
