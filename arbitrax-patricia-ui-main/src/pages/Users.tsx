import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Users = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">User Management</h1>
      <Card>
        <CardHeader><CardTitle>User Administration</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">User management coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default Users;
