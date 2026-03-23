import { useMemo } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Switch } from '@/components/ui/switch';
import { Bot, TrendingUp, Zap, BarChart3, Target, Shuffle, Brain, Gauge, LineChart, Settings } from 'lucide-react';
import { useEngineStatus, usePatriciaState, useStrategies, useUpdateStrategy } from '@/hooks/use-engine-data';

interface Strategy {
  id: string;
  engineId: string;
  name: string;
  description: string;
  type: 'arbitrage' | 'momentum' | 'mean-reversion' | 'ai' | 'grid' | 'sentiment';
  exchanges: string[];
  enabled: boolean;
  performance: {
    roi: number;
    trades: number;
    successRate: number;
  };
  icon: React.ComponentType<any>;
}

const strategies: Strategy[] = [
  {
    id: 'oliver',
    engineId: 'arbitrage',
    name: 'Oliver (Arbitrage)',
    description: 'Cross-exchange arbitrage opportunities detection',
    type: 'arbitrage',
    exchanges: ['Binance', 'Coinbase', 'Kraken'],
    enabled: true,
    performance: { roi: 15.2, trades: 342, successRate: 82.1 },
    icon: Shuffle
  },
  {
    id: 'liam',
    engineId: 'triangular_arbitrage',
    name: 'Liam (Triangular)',
    description: 'Triangular arbitrage within single exchanges',
    type: 'arbitrage',
    exchanges: ['Binance', 'Coinbase'],
    enabled: true,
    performance: { roi: 12.7, trades: 156, successRate: 78.9 },
    icon: Target
  },
  {
    id: 'sophie',
    engineId: 'grid_trading',
    name: 'Sophie (Grid)',
    description: 'Grid trading in ranging markets',
    type: 'grid',
    exchanges: ['Binance', 'Coinbase', 'IBKR'],
    enabled: false,
    performance: { roi: 8.4, trades: 89, successRate: 71.2 },
    icon: BarChart3
  },
  {
    id: 'freya',
    engineId: 'mean_reversion',
    name: 'Freya (Mean Reversion)',
    description: 'Statistical mean reversion trading',
    type: 'mean-reversion',
    exchanges: ['All CEX', 'IBKR'],
    enabled: true,
    performance: { roi: 18.9, trades: 234, successRate: 85.7 },
    icon: TrendingUp
  },
  {
    id: 'nigel',
    engineId: 'breakout',
    name: 'Nigel (Breakout)',
    description: 'Momentum breakout pattern recognition',
    type: 'momentum',
    exchanges: ['Binance', 'IBKR'],
    enabled: true,
    performance: { roi: 22.1, trades: 178, successRate: 76.3 },
    icon: Zap
  },
  {
    id: 'deborah',
    engineId: 'supertrend',
    name: 'Deborah (Supertrend)',
    description: 'Supertrend indicator based trading',
    type: 'momentum',
    exchanges: ['All CEX', 'IBKR'],
    enabled: true,
    performance: { roi: 14.6, trades: 198, successRate: 79.4 },
    icon: LineChart
  },
  {
    id: 'theo',
    engineId: 'sentiment_nlp',
    name: 'Theo (Sentiment/NLP)',
    description: 'Social sentiment and NLP analysis',
    type: 'sentiment',
    exchanges: ['Binance', 'Coinbase'],
    enabled: true,
    performance: { roi: 25.8, trades: 123, successRate: 81.2 },
    icon: Brain
  },
  {
    id: 'patricia',
    engineId: 'quant_model_switcher',
    name: 'Patricia (Model Switcher)',
    description: 'AI-powered strategy selection and switching',
    type: 'ai',
    exchanges: ['All'],
    enabled: true,
    performance: { roi: 31.4, trades: 456, successRate: 88.9 },
    icon: Bot
  },
  {
    id: 'statarb',
    engineId: 'statistical_arbitrage',
    name: 'StatArb (Statistical Arbitrage)',
    description: 'Statistical arbitrage using correlation analysis',
    type: 'arbitrage',
    exchanges: ['All CEX'],
    enabled: false,
    performance: { roi: 9.7, trades: 67, successRate: 73.1 },
    icon: Gauge
  },
  {
    id: 'aioverride',
    engineId: 'volatility_switcher',
    name: 'AI Override (Manual + Patricia)',
    description: 'Manual trading with Patricia AI assistance',
    type: 'ai',
    exchanges: ['All'],
    enabled: false,
    performance: { roi: 19.3, trades: 45, successRate: 91.1 },
    icon: Settings
  }
];

const Strategies = () => {
  const { data: patricia } = usePatriciaState();
  const { data: engineStatus, isLoading } = useEngineStatus();
  const { data: strategiesFromApi = [] } = useStrategies();
  const updateStrategy = useUpdateStrategy();

  const strategyStateMap = useMemo(() => {
    const map: Record<string, { enabled: boolean; active: boolean; roi: number; trades: number; successRate: number }> = {};
    for (const status of strategiesFromApi) {
      map[status.strategy_id] = {
        enabled: status.enabled,
        active: status.active,
        roi: status.pnl,
        trades: status.trades,
        successRate: status.success_rate,
      };
    }
    for (const status of engineStatus?.strategy_status ?? []) {
      map[status.strategy_id] = {
        enabled: status.enabled,
        active: status.active,
        roi: status.pnl,
        trades: status.trades,
        successRate: status.success_rate,
      };
    }
    return map;
  }, [engineStatus]);

  const getTypeColor = (type: Strategy['type']) => {
    const colors = {
      arbitrage: 'bg-blue-100 text-blue-800',
      momentum: 'bg-green-100 text-green-800',
      'mean-reversion': 'bg-purple-100 text-purple-800',
      ai: 'bg-red-100 text-red-800',
      grid: 'bg-yellow-100 text-yellow-800',
      sentiment: 'bg-pink-100 text-pink-800'
    };
    return colors[type];
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Trading Strategies</h1>
          <p className="text-muted-foreground">
            Manage and monitor your AI-powered trading strategies
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="outline">
            Active: {patricia?.current_focus ?? 'unknown'}
          </Badge>
          <Badge variant={patricia?.state === 'active' ? 'default' : 'secondary'}>
            Patricia {patricia?.state === 'active' ? 'Active' : 'Inactive'}
          </Badge>
        </div>
      </div>

      {/* Strategy Grid */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
        {strategies.map((strategy) => {
          const Icon = strategy.icon;
          const liveState = strategyStateMap[strategy.engineId];
          const isActive = !!liveState?.active || patricia?.current_focus === strategy.engineId;
          const isEnabled = liveState?.enabled ?? strategy.enabled;
          const roi = liveState?.roi ?? strategy.performance.roi;
          const trades = liveState?.trades ?? strategy.performance.trades;
          const successRate = liveState?.successRate ?? strategy.performance.successRate;
          
          return (
            <Card key={strategy.id} className={`transition-all ${isActive ? 'ring-2 ring-blue-500' : ''}`}>
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className={`p-2 rounded-lg ${isEnabled ? 'bg-blue-100' : 'bg-gray-100'}`}>
                      <Icon className={`h-5 w-5 ${isEnabled ? 'text-blue-600' : 'text-gray-500'}`} />
                    </div>
                    <div>
                      <CardTitle className="text-lg">{strategy.name}</CardTitle>
                      {isActive && (
                        <Badge variant="default" className="text-xs mt-1">
                          Currently Active
                        </Badge>
                      )}
                    </div>
                  </div>
                  <Switch
                    checked={isEnabled}
                    disabled={updateStrategy.isPending}
                    onCheckedChange={(enabled) => updateStrategy.mutate({ strategyId: strategy.engineId, enabled })}
                  />
                </div>
                <Badge className={`w-fit text-xs ${getTypeColor(strategy.type)}`}>
                  {strategy.type.replace('-', ' ').toUpperCase()}
                </Badge>
              </CardHeader>
              
              <CardContent className="space-y-4">
                <CardDescription className="text-sm">
                  {strategy.description}
                </CardDescription>
                
                {/* Performance Metrics */}
                <div className="grid grid-cols-3 gap-3 text-center">
                  <div>
                    <div className="text-lg font-bold text-green-600">
                      {roi.toFixed(2)}%
                    </div>
                    <div className="text-xs text-muted-foreground">ROI</div>
                  </div>
                  <div>
                    <div className="text-lg font-bold">
                      {trades}
                    </div>
                    <div className="text-xs text-muted-foreground">Trades</div>
                  </div>
                  <div>
                    <div className="text-lg font-bold">
                      {successRate.toFixed(1)}%
                    </div>
                    <div className="text-xs text-muted-foreground">Success</div>
                  </div>
                </div>
                
                {/* Exchanges */}
                <div>
                  <div className="text-sm font-medium mb-2">Compatible Exchanges:</div>
                  <div className="flex flex-wrap gap-1">
                    {strategy.exchanges.map((exchange) => (
                      <Badge key={exchange} variant="outline" className="text-xs">
                        {exchange}
                      </Badge>
                    ))}
                  </div>
                </div>
                
                <Button 
                  variant="outline" 
                  size="sm" 
                  className="w-full"
                  disabled={!isEnabled}
                >
                  Configure Strategy
                </Button>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Summary Stats */}
      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardContent className="p-4">
            <div className="text-2xl font-bold">
              {(engineStatus?.strategy_status.filter((s) => s.enabled).length ?? 0)}/{engineStatus?.strategy_status.length ?? 0}
            </div>
            <div className="text-sm text-muted-foreground">Active Strategies</div>
          </CardContent>
        </Card>
        
        <Card>
          <CardContent className="p-4">
            <div className="text-2xl font-bold text-green-600">
              {strategies
                .filter(s => strategyStateMap[s.engineId]?.enabled)
                .reduce((sum, s) => sum + (strategyStateMap[s.engineId]?.roi ?? 0), 0)
                .toFixed(1)}%
            </div>
            <div className="text-sm text-muted-foreground">Combined ROI</div>
          </CardContent>
        </Card>
        
        <Card>
          <CardContent className="p-4">
            <div className="text-2xl font-bold">
              {strategies
                .filter(s => strategyStateMap[s.engineId]?.enabled)
                .reduce((sum, s) => sum + (strategyStateMap[s.engineId]?.trades ?? 0), 0)}
            </div>
            <div className="text-sm text-muted-foreground">Total Trades</div>
          </CardContent>
        </Card>
        
        <Card>
          <CardContent className="p-4">
            <div className="text-2xl font-bold">
              {(strategies
                .filter(s => strategyStateMap[s.engineId]?.enabled)
                .reduce((sum, s) => sum + (strategyStateMap[s.engineId]?.successRate ?? 0), 0) / 
                (engineStatus?.strategy_status.filter((s) => s.enabled).length || 1)
              ).toFixed(1)}%
            </div>
            <div className="text-sm text-muted-foreground">Avg Success Rate</div>
          </CardContent>
        </Card>
      </div>
      {isLoading && <div className="text-sm text-muted-foreground">Loading strategy status...</div>}
    </div>
  );
};

export default Strategies;
