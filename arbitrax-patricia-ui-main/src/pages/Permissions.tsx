import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Permissions = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">User Permissions</h1>
      <Card>
        <CardHeader><CardTitle>Role Management</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Permission management coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default Permissions;
