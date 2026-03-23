import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const InvestorDashboard = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Investor Dashboard</h1>
      <Card>
        <CardHeader><CardTitle>Investment Overview</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Investor portal coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default InvestorDashboard;
