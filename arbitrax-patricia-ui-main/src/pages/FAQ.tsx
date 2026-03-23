import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

const FAQ = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Frequently Asked Questions</h1>
      <Card>
        <CardHeader><CardTitle>FAQ System</CardTitle></CardHeader>
        <CardContent><p className="text-muted-foreground">FAQ section coming soon</p></CardContent>
      </Card>
    </div>
  );
};

export default FAQ;
