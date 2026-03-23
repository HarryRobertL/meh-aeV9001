
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { TrendingUp, TrendingDown, AlertTriangle, Bot, DollarSign, Activity } from 'lucide-react';
import { useEngineStatus, usePatriciaState, useTradeLogs } from '@/hooks/use-engine-data';
import { useLiveSocket } from '@/hooks/use-live-socket';

const Dashboard = () => {
  const { data: status, isLoading: loadingStatus } = useEngineStatus();
  const { data: patricia } = usePatriciaState();
  const { data: tradeLogs = [], isLoading: loadingLogs } = useTradeLogs();
  const { events } = useLiveSocket();

  const now = new Date();
  const dayAgo = new Date(now.getTime() - 24 * 60 * 60 * 1000);
  const weekAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);
  const monthAgo = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000);
  const dailyTrades = tradeLogs.filter((log) => new Date(log.opened_at) >= dayAgo);
  const weeklyTrades = tradeLogs.filter((log) => new Date(log.opened_at) >= weekAgo);
  const monthlyTrades = tradeLogs.filter((log) => new Date(log.opened_at) >= monthAgo);
  const profitableTrades = tradeLogs.filter((log) => log.pnl > 0);

  const totalPnl = tradeLogs.reduce((sum, log) => sum + log.pnl, 0);
  const dailyPnl = dailyTrades.reduce((sum, log) => sum + log.pnl, 0);
  const weeklyPnl = weeklyTrades.reduce((sum, log) => sum + log.pnl, 0);
  const monthlyPnl = monthlyTrades.reduce((sum, log) => sum + log.pnl, 0);
  const successRate = tradeLogs.length > 0 ? (profitableTrades.length / tradeLogs.length) * 100 : 0;
  const baseCapital = tradeLogs.reduce((sum, log) => sum + Math.abs(log.entry_price * log.size), 0);
  const totalRoi = baseCapital > 0 ? (totalPnl / baseCapital) * 100 : 0;

  const recentAlerts = events
    .filter((event) => event.type === 'warning' || event.type === 'error' || event.type === 'trade_opened')
    .slice(0, 3)
    .map((event) => {
      const asRecord = typeof event.payload === 'object' && event.payload !== null ? event.payload as Record<string, unknown> : {};
      const message =
        event.type === 'trade_opened'
          ? `New trade opened: ${String(asRecord.symbol ?? 'unknown')}`
          : String(asRecord.message ?? event.type);

      return {
        id: event.id,
        type: event.type === 'error' ? 'warning' : event.type === 'warning' ? 'warning' : 'success',
        message,
        time: new Date(event.timestamp).toLocaleTimeString(),
      };
    });

  const liveFeed = events
    .filter((event) => event.type === 'patricia_update' || event.type === 'log')
    .slice(0, 8)
    .map((event) => {
      if (event.type === 'patricia_update' && typeof event.payload === 'object' && event.payload !== null) {
        const payload = event.payload as Record<string, unknown>;
        return `Patricia focus: ${String(payload.current_focus ?? 'unknown')}`;
      }
      if (typeof event.payload === 'object' && event.payload !== null) {
        const payload = event.payload as Record<string, unknown>;
        return `${String(payload.event_type ?? 'log')}: ${String(payload.message ?? '')}`;
      }
      return 'Engine activity event';
    });

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Dashboard</h1>
          <p className="text-muted-foreground">
            Welcome back! Here&apos;s what&apos;s happening with your trading.
          </p>
        </div>
        <Badge variant={patricia?.state === 'active' ? 'default' : 'secondary'} className="text-sm">
          <Bot className="w-4 h-4 mr-1" />
          Patricia {patricia?.state === 'active' ? 'Active' : 'Inactive'}
        </Badge>
      </div>

      {/* Key Metrics */}
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Total P&L</CardTitle>
            <DollarSign className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold text-green-600">
              ${totalPnl.toFixed(2)}
            </div>
            <p className="text-xs text-muted-foreground">
              {totalRoi.toFixed(2)}% total ROI
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Daily P&L</CardTitle>
            <TrendingUp className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className={`text-2xl font-bold ${dailyPnl >= 0 ? 'text-green-600' : 'text-red-600'}`}>
              {dailyPnl >= 0 ? '+' : ''}${dailyPnl.toFixed(2)}
            </div>
            <p className="text-xs text-muted-foreground">
              last 24 hours
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Success Rate</CardTitle>
            <Activity className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{successRate.toFixed(1)}%</div>
            <Progress value={successRate} className="mt-2" />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Active Strategies</CardTitle>
            <Bot className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{status?.active_strategies ?? 0}/{status?.strategy_status.length ?? 0}</div>
            <p className="text-xs text-muted-foreground">
              Currently: {patricia?.current_focus ?? 'unknown'}
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        {/* Patricia Status */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Bot className="h-5 w-5" />
              Patricia AI Status
            </CardTitle>
            <CardDescription>
              Real-time AI decision making and strategy management
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex justify-between items-center">
              <span className="text-sm font-medium">Current Strategy:</span>
              <Badge variant="outline">{patricia?.current_focus ?? 'unknown'}</Badge>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm font-medium">Confidence Level:</span>
              <span className="font-bold">{Math.round((patricia?.confidence ?? 0) * 100)}%</span>
            </div>
            <Progress value={(patricia?.confidence ?? 0) * 100} />
            
            {patricia && (
              <div className="text-xs text-muted-foreground">
                Last decision: {patricia.last_decision} 
                <br />
                {new Date(patricia.updated_at).toLocaleTimeString()}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Recent Alerts */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5" />
              Recent Alerts
            </CardTitle>
            <CardDescription>
              Latest system notifications and trade alerts
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-3">
              {recentAlerts.map((alert) => (
                <div key={alert.id} className="flex items-start gap-3 p-3 border rounded-lg">
                  <div className={`w-2 h-2 rounded-full mt-2 ${
                    alert.type === 'success' ? 'bg-green-500' :
                    alert.type === 'warning' ? 'bg-yellow-500' : 'bg-blue-500'
                  }`} />
                  <div className="flex-1 space-y-1">
                    <p className="text-sm">{alert.message}</p>
                    <p className="text-xs text-muted-foreground">{alert.time}</p>
                  </div>
                </div>
              ))}
              {recentAlerts.length === 0 && (
                <div className="text-sm text-muted-foreground">No recent alerts.</div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Patricia Live Feed */}
      <Card>
        <CardHeader>
          <CardTitle>Patricia Live Feed</CardTitle>
          <CardDescription>
            Real-time AI activity and decision making
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-2">
            {liveFeed.map((feed, index) => (
              <div key={index} className="flex items-center gap-2 text-sm">
                <div className="w-2 h-2 bg-blue-500 rounded-full animate-pulse" />
                <span className="text-muted-foreground">
                  {new Date().toLocaleTimeString()}
                </span>
                <span>{feed}</span>
              </div>
            ))}
            {liveFeed.length === 0 && (
              <div className="text-sm text-muted-foreground">Awaiting live engine events...</div>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Performance Overview */}
      <div className="grid gap-6 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Weekly P&L</CardTitle>
          </CardHeader>
          <CardContent>
            <div className={`text-2xl font-bold ${weeklyPnl >= 0 ? 'text-green-600' : 'text-red-600'}`}>
              {weeklyPnl >= 0 ? '+' : ''}${weeklyPnl.toFixed(2)}
            </div>
            <div className={`flex items-center gap-1 text-sm mt-1 ${weeklyPnl >= 0 ? 'text-green-600' : 'text-red-600'}`}>
              {weeklyPnl >= 0 ? <TrendingUp className="h-4 w-4" /> : <TrendingDown className="h-4 w-4" />}
              rolling 7-day performance
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Monthly P&L</CardTitle>
          </CardHeader>
          <CardContent>
            <div className={`text-2xl font-bold ${monthlyPnl >= 0 ? 'text-green-600' : 'text-red-600'}`}>
              {monthlyPnl >= 0 ? '+' : ''}${monthlyPnl.toFixed(2)}
            </div>
            <div className={`flex items-center gap-1 text-sm mt-1 ${monthlyPnl >= 0 ? 'text-green-600' : 'text-red-600'}`}>
              {monthlyPnl >= 0 ? <TrendingUp className="h-4 w-4" /> : <TrendingDown className="h-4 w-4" />}
              rolling 30-day performance
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Total Trades</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{tradeLogs.length}</div>
            <div className="text-sm text-muted-foreground mt-1">
              {tradeLogs.length > 0 ? Math.round(tradeLogs.length / 30) : 0} avg per day
            </div>
          </CardContent>
        </Card>
      </div>
      {(loadingStatus || loadingLogs) && (
        <div className="text-sm text-muted-foreground">Loading live engine metrics...</div>
      )}
    </div>
  );
};

export default Dashboard;
