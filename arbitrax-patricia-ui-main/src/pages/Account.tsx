import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const Account = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Account Settings</h1>
      <Card>
        <CardHeader><CardTitle>Profile Information</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">Account management coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default Account;
