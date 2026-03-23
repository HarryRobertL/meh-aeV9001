import { Link } from 'react-router-dom';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Bot } from 'lucide-react';

const Register = () => {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-purple-50 p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <div className="mx-auto w-16 h-16 rounded-2xl flex items-center justify-center">
            <img src="/SVG.png" alt="ArbitraX Logo" className="h-16 w-16" />
          </div>
          <CardTitle className="text-2xl font-ubuntu font-medium">Join ArbitraX</CardTitle>
          <CardDescription>
            Get started with AI-powered trading automation
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="text-center space-y-4">
            <p className="text-sm text-muted-foreground">
              Registration is currently invite-only. Connect your wallet to check eligibility.
            </p>
            <Button asChild className="w-full">
              <Link to="/login">Connect Wallet</Link>
            </Button>
            <p className="text-xs text-muted-foreground">
              Already have access? <Link to="/login" className="text-blue-600 hover:underline">Sign in</Link>
            </p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default Register;
