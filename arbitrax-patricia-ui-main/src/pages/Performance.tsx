
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';

const Performance = () => {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Performance Analytics</h1>
        <p className="text-muted-foreground">
          Comprehensive performance metrics and trading analytics
        </p>
      </div>
      
      <Card>
        <CardHeader>
          <CardTitle>Performance Dashboard</CardTitle>
          <CardDescription>Interactive charts and metrics coming soon</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="h-96 flex items-center justify-center border-2 border-dashed border-gray-300 rounded-lg">
            <p className="text-muted-foreground">Performance charts will be displayed here</p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default Performance;
