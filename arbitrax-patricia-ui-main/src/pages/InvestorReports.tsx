import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const InvestorReports = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Investor Reports</h1>
      <Card>
        <CardHeader><CardTitle>Performance Reports</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Investor reports coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default InvestorReports;
