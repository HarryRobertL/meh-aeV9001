import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Admin = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Admin Panel</h1>
      <Card>
        <CardHeader><CardTitle>System Administration</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Admin controls coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default Admin;
