import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Bot, RefreshCw, Home } from "lucide-react";
import { Link } from "react-router-dom";

const ErrorPage = () => {
  const handleRefresh = () => {
    window.location.reload();
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-background p-4">
      <Card className="w-full max-w-md text-center">
        <CardHeader>
          <div className="mx-auto w-16 h-16 rounded-2xl flex items-center justify-center mb-4">
            <img src="/SVG.png" alt="ArbitraX Logo" className="h-16 w-16" />
          </div>
          <CardTitle className="text-2xl font-bold font-ubuntu font-medium">Something went wrong</CardTitle>
          <CardDescription>
            We encountered an unexpected error
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-muted-foreground">
            Don't worry, Patricia is working on it. Please try refreshing the page or return to the dashboard.
          </p>
          <div className="flex flex-col gap-2">
            <Button onClick={handleRefresh}>
              <RefreshCw className="mr-2 h-4 w-4" />
              Refresh Page
            </Button>
            <Button variant="outline" asChild>
              <Link to="/dashboard">
                <Home className="mr-2 h-4 w-4" />
                Back to Dashboard
              </Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default ErrorPage;
