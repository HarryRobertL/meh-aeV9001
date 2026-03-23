import { useMemo, useState } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Activity, TrendingUp, TrendingDown, Zap, RefreshCw } from 'lucide-react';
import { api } from '@/lib/api';
import { useEngineStatus, useLiveTrades, usePatriciaState } from '@/hooks/use-engine-data';
import { useLiveSocket } from '@/hooks/use-live-socket';
import type { LiveTrade } from '@/lib/contracts';

const Live = () => {
  const { data: trades = [], refetch: refetchTrades, isLoading } = useLiveTrades();
  const { data: status } = useEngineStatus();
  const { data: patricia } = usePatriciaState();
  const { events, connectionState } = useLiveSocket();
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isTogglingEngine, setIsTogglingEngine] = useState(false);

  const refreshData = async () => {
    setIsRefreshing(true);
    await refetchTrades();
    setIsRefreshing(false);
  };

  const toggleEngine = async () => {
    setIsTogglingEngine(true);
    try {
      if (status?.running) {
        await api.stopEngine();
      } else {
        await api.startEngine();
      }
    } finally {
      setIsTogglingEngine(false);
    }
  };

  const liveFeed = useMemo(() => {
    return events.slice(0, 8).map((event) => {
      if (event.type === 'patricia_update' && typeof event.payload === 'object' && event.payload !== null) {
        const payload = event.payload as Record<string, unknown>;
        return `Patricia shifted focus to ${String(payload.current_focus ?? 'unknown')}`;
      }
      if (typeof event.payload === 'object' && event.payload !== null) {
        const payload = event.payload as Record<string, unknown>;
        return `${String(payload.event_type ?? event.type)}: ${String(payload.message ?? '')}`;
      }
      return event.type;
    });
  }, [events]);

  const getStatusColor = (status: LiveTrade['status']) => {
    switch (status) {
      case 'executed': return 'bg-green-100 text-green-800';
      case 'open': return 'bg-blue-100 text-blue-800';
      case 'pending': return 'bg-yellow-100 text-yellow-800';
      case 'failed': return 'bg-red-100 text-red-800';
      case 'closed_profit': return 'bg-green-100 text-green-800';
      case 'closed_loss': return 'bg-red-100 text-red-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  const getTypeIcon = (type: LiveTrade['side']) => {
    switch (type) {
      case 'buy': return <TrendingUp className="h-4 w-4 text-green-600" />;
      case 'sell': return <TrendingDown className="h-4 w-4 text-red-600" />;
      case 'arbitrage': return <Zap className="h-4 w-4 text-blue-600" />;
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Live Trading</h1>
          <p className="text-muted-foreground">
            Real-time trading activity and AI decision making
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant={status?.running ? 'destructive' : 'default'}
            size="sm"
            onClick={toggleEngine}
            disabled={isTogglingEngine}
          >
            {status?.running ? 'Stop Engine' : 'Start Engine'}
          </Button>
          <Button 
            variant="outline" 
            size="sm" 
            onClick={refreshData}
            disabled={isRefreshing}
          >
            <RefreshCw className={`h-4 w-4 mr-2 ${isRefreshing ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
          <Badge variant={patricia?.state === 'active' ? 'default' : 'secondary'}>
            <Activity className="w-4 h-4 mr-1" />
            Patricia {patricia?.state === 'active' ? 'Active' : 'Inactive'}
          </Badge>
          <Badge variant={connectionState === 'open' ? 'default' : 'secondary'}>
            WS {connectionState}
          </Badge>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        {/* Live Trade Queue */}
        <Card>
          <CardHeader>
            <CardTitle>Live Trade Queue</CardTitle>
            <CardDescription>
              Active and recent trading operations
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-3 max-h-96 overflow-y-auto">
              {trades.map((trade) => (
                <div key={trade.id} className="border rounded-lg p-3 space-y-2">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      {getTypeIcon(trade.side)}
                      <span className="font-medium">{trade.symbol}</span>
                      <Badge variant="outline" className="text-xs">
                        {trade.strategy}
                      </Badge>
                    </div>
                    <Badge className={`text-xs ${getStatusColor(trade.status)}`}>
                      {trade.status}
                    </Badge>
                  </div>
                  
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <span className="text-muted-foreground">Exchange:</span>
                      <div className="font-medium">{trade.exchange ?? 'n/a'}</div>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Latency:</span>
                      <div className="font-medium">
                        {trade.latency_ms != null ? `${trade.latency_ms}ms` : 'unknown'}
                      </div>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Price:</span>
                      <div className="font-medium">${trade.entry_price.toFixed(2)}</div>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Quantity:</span>
                      <div className="font-medium">{trade.size.toFixed(4)}</div>
                    </div>
                  </div>
                  
                  <div className="text-xs text-muted-foreground">
                    {new Date(trade.timestamp).toLocaleTimeString()}
                  </div>
                </div>
              ))}
              {trades.length === 0 && (
                <div className="text-sm text-muted-foreground">
                  {isLoading ? 'Loading live trades...' : 'No live trades currently available.'}
                </div>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Patricia AI Feed */}
        <Card>
          <CardHeader>
            <CardTitle>Patricia AI Activity</CardTitle>
            <CardDescription>
              Real-time AI analysis and decision making
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {/* Current Status */}
              <div className="border rounded-lg p-3 bg-blue-50">
                <div className="flex items-center gap-2 mb-2">
                  <Activity className="h-4 w-4 text-blue-600" />
                  <span className="font-medium">Current Strategy</span>
                </div>
                <div className="text-lg font-bold text-blue-600">
                  {(patricia?.current_focus ?? 'unknown').toUpperCase()}
                </div>
                <div className="text-sm text-muted-foreground">
                  Confidence: {Math.round((patricia?.confidence ?? 0) * 100)}%
                </div>
              </div>

              {/* Live Feed */}
              <div className="space-y-2">
                <h4 className="font-medium text-sm">Live Analysis Feed:</h4>
                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {liveFeed.map((feed, index) => (
                    <div key={index} className="flex items-start gap-2 p-2 border rounded text-sm">
                      <div className="w-2 h-2 bg-blue-500 rounded-full mt-2 animate-pulse" />
                      <div className="flex-1">
                        <div className="text-muted-foreground text-xs">
                          {new Date().toLocaleTimeString()}
                        </div>
                        <div>{feed}</div>
                      </div>
                    </div>
                  ))}
                  {liveFeed.length === 0 && (
                    <div className="text-sm text-muted-foreground">Waiting for live stream events...</div>
                  )}
                </div>
              </div>

              {/* Recent Decisions */}
              {patricia && (
                <div className="border rounded-lg p-3">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-sm font-medium">Latest Patricia Decision</span>
                    <span className="text-xs text-muted-foreground">
                      {new Date(patricia.updated_at).toLocaleTimeString()}
                    </span>
                  </div>
                  <div className="text-sm">
                    Focus: {patricia.current_focus}
                  </div>
                  <div className="text-xs text-muted-foreground mt-1">
                    {patricia.last_decision}
                  </div>
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Performance Metrics */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardContent className="p-4">
            <div className="flex items-center gap-2 mb-2">
              <Activity className="h-4 w-4 text-blue-600" />
              <span className="text-sm font-medium">Active Trades</span>
            </div>
            <div className="text-2xl font-bold">
              {trades.filter(t => t.status === 'pending' || t.status === 'open').length}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center gap-2 mb-2">
              <TrendingUp className="h-4 w-4 text-green-600" />
              <span className="text-sm font-medium">Session Profit</span>
            </div>
            <div className="text-2xl font-bold text-green-600">
              ${status?.metrics.realized_pnl?.toFixed(2) ?? '0.00'}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center gap-2 mb-2">
              <Zap className="h-4 w-4 text-yellow-600" />
              <span className="text-sm font-medium">Executed Trades</span>
            </div>
            <div className="text-2xl font-bold">
              {status?.metrics.total_trades ?? 0}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center gap-2 mb-2">
              <Activity className="h-4 w-4 text-purple-600" />
              <span className="text-sm font-medium">Success Rate</span>
            </div>
            <div className="text-2xl font-bold">
              {status?.metrics.win_rate != null ? `${Math.round(status.metrics.win_rate)}%` : 'unknown'}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default Live;
