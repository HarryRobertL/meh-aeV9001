
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

const Alerts = () => {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Trading Alerts</h1>
        <p className="text-muted-foreground">
          System alerts and trading notifications
        </p>
      </div>
      
      <Card>
        <CardHeader>
          <CardTitle>Alert Management</CardTitle>
          <CardDescription>Configure and view trading alerts</CardDescription>
        </CardHeader>
        <CardContent>
          <p className="text-muted-foreground">Alert system coming soon</p>
        </CardContent>
      </Card>
    </div>
  );
};

export default Alerts;
