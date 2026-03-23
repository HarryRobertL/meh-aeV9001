import { useState, useMemo } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Badge } from '@/components/ui/badge';
import { Download, Search } from 'lucide-react';
import { useTradeLogs } from '@/hooks/use-engine-data';
import type { TradeLog } from '@/lib/contracts';

const TradeLogs = () => {
  const [searchTerm, setSearchTerm] = useState('');
  const [strategyFilter, setStrategyFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const { data: logs = [], isLoading } = useTradeLogs();

  const filteredLogs = useMemo(() => {
    return logs.filter(log => {
      const matchesSearch = log.symbol.toLowerCase().includes(searchTerm.toLowerCase()) ||
                           log.strategy.toLowerCase().includes(searchTerm.toLowerCase());
      const matchesStrategy = strategyFilter === 'all' || log.strategy === strategyFilter;
      const matchesStatus = statusFilter === 'all' || log.result === statusFilter;
      
      return matchesSearch && matchesStrategy && matchesStatus;
    });
  }, [logs, searchTerm, strategyFilter, statusFilter]);

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'executed':
      case 'closed_profit':
        return <Badge className="bg-green-100 text-green-800">Completed</Badge>;
      case 'failed':
      case 'closed_loss':
        return <Badge variant="destructive">Failed</Badge>;
      case 'open':
      case 'pending':
        return <Badge variant="secondary">Pending</Badge>;
      default:
        return <Badge variant="outline">{status}</Badge>;
    }
  };

  const getROIColor = (roi: number) => {
    if (roi > 0) return 'text-green-600';
    if (roi < 0) return 'text-red-600';
    return 'text-gray-600';
  };

  const formatDate = (date: Date) => {
    return date.toLocaleDateString('en-GB', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric'
    });
  };

  const formatTime = (date: Date) => {
    return date.toLocaleTimeString('en-GB', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      timeZone: 'UTC'
    });
  };

  const strategies = Array.from(new Set(logs.map((log) => log.strategy))).sort();

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold tracking-tight font-ubuntu font-medium">Trade Logs</h1>
        <Button>
          <Download className="h-4 w-4 mr-2" />
          Export
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Trade History</CardTitle>
          <CardDescription>
            View and filter all executed trades across strategies
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col sm:flex-row gap-4 mb-6">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder="Search by asset or strategy..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-10"
              />
            </div>
            <Select value={strategyFilter} onValueChange={setStrategyFilter}>
              <SelectTrigger className="w-full sm:w-[180px]">
                <SelectValue placeholder="Filter by strategy" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Strategies</SelectItem>
                {strategies.map((strategy) => (
                  <SelectItem key={strategy} value={strategy}>{strategy}</SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Select value={statusFilter} onValueChange={setStatusFilter}>
              <SelectTrigger className="w-full sm:w-[180px]">
                <SelectValue placeholder="Filter by status" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Status</SelectItem>
                <SelectItem value="executed">Completed</SelectItem>
                <SelectItem value="failed">Failed</SelectItem>
                <SelectItem value="pending">Pending</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="rounded-md border overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="min-w-[100px]">Date</TableHead>
                  <TableHead className="min-w-[100px]">Time (UTC)</TableHead>
                  <TableHead className="min-w-[100px]">Latency (ms)</TableHead>
                  <TableHead className="min-w-[100px]">Strategy</TableHead>
                  <TableHead className="min-w-[100px]">Asset</TableHead>
                  <TableHead className="min-w-[80px]">Action</TableHead>
                  <TableHead className="min-w-[100px]">% Return</TableHead>
                  <TableHead className="min-w-[100px]">Profit (£)</TableHead>
                  <TableHead className="min-w-[100px]">Balance (£)</TableHead>
                  <TableHead className="min-w-[120px]">News Catalyst</TableHead>
                  <TableHead className="min-w-[120px]">Verification Source</TableHead>
                  <TableHead className="min-w-[100px]">Type</TableHead>
                  <TableHead className="min-w-[120px]">Exchange</TableHead>
                  <TableHead className="min-w-[100px]">Price</TableHead>
                  <TableHead className="min-w-[100px]">Quantity</TableHead>
                  <TableHead className="min-w-[100px]">Profit ($)</TableHead>
                  <TableHead className="min-w-[80px]">ROI %</TableHead>
                  <TableHead className="min-w-[100px]">Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filteredLogs.map((log) => (
                  <TableRow key={log.id}>
                    <TableCell className="font-mono text-sm">
                      {formatDate(new Date(log.opened_at))}
                    </TableCell>
                    <TableCell className="font-mono text-sm">
                      {formatTime(new Date(log.opened_at))}
                    </TableCell>
                    <TableCell className="font-mono text-sm">
                      {log.latency_ms != null ? `${log.latency_ms}ms` : 'unknown'}
                    </TableCell>
                    <TableCell>
                      <Badge variant="outline">{log.strategy}</Badge>
                    </TableCell>
                    <TableCell className="font-medium">{log.symbol}</TableCell>
                    <TableCell>
                      <Badge variant={log.side === 'buy' ? 'default' : 'secondary'}>
                        {log.side.toUpperCase()}
                      </Badge>
                    </TableCell>
                    <TableCell className={getROIColor(log.pnl)}>
                      {log.entry_price > 0 ? ((log.pnl / log.entry_price) * 100).toFixed(2) : 'unknown'}%
                    </TableCell>
                    <TableCell className={log.pnl >= 0 ? 'text-green-600' : 'text-red-600'}>
                      unknown
                    </TableCell>
                    <TableCell className="font-mono">
                      {log.balance_after != null ? `$${log.balance_after.toFixed(2)}` : 'unknown'}
                    </TableCell>
                    <TableCell className="text-sm">
                      {log.raw_event ?? 'engine_event'}
                    </TableCell>
                    <TableCell className="text-sm">
                      engine_log
                    </TableCell>
                    <TableCell className="capitalize">{log.side}</TableCell>
                    <TableCell className="text-sm">{log.exchange ?? 'unknown'}</TableCell>
                    <TableCell>${log.entry_price.toLocaleString()}</TableCell>
                    <TableCell>{log.size}</TableCell>
                    <TableCell className={log.pnl >= 0 ? 'text-green-600' : 'text-red-600'}>
                      ${log.pnl.toFixed(2)}
                    </TableCell>
                    <TableCell className={getROIColor(log.pnl)}>
                      {log.entry_price > 0 ? ((log.pnl / log.entry_price) * 100).toFixed(2) : 'unknown'}%
                    </TableCell>
                    <TableCell>{getStatusBadge(log.result)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>

          {!isLoading && filteredLogs.length === 0 && (
            <div className="text-center py-8 text-muted-foreground">
              No trades found matching your filters.
            </div>
          )}
          {isLoading && (
            <div className="text-center py-8 text-muted-foreground">
              Loading trade logs...
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
};

export default TradeLogs;
