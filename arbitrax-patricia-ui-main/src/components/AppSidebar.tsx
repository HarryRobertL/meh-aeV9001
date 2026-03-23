import { 
  Activity, BarChart3, Shield, Settings, Users, FileText, 
  AlertTriangle, CreditCard, Download, Bell, HelpCircle,
  BookOpen, TrendingUp, Database, Eye, Crown, FileBarChart,
  Zap, Home, Bot
} from 'lucide-react';
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarSeparator,
} from '@/components/ui/sidebar';
import { useAuth } from '@/lib/auth-context';
import { Link, useLocation } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';

const navigationItems = [
  {
    title: "Trading",
    items: [
      { title: "Dashboard", url: "/dashboard", icon: Home },
      { title: "Strategies", url: "/strategies", icon: Bot },
      { title: "Live Trading", url: "/live", icon: Activity },
      { title: "Trade Logs", url: "/tradelogs", icon: FileText },
      { title: "Performance", url: "/performance", icon: BarChart3 },
      { title: "Alerts", url: "/alerts", icon: AlertTriangle },
    ]
  },
  {
    title: "Account",
    items: [
      { title: "Profile", url: "/account", icon: CreditCard },
      { title: "Security", url: "/security", icon: Shield },
      { title: "Permissions", url: "/permissions", icon: Users },
    ]
  },
  {
    title: "Analytics",
    items: [
      { title: "Export Data", url: "/export", icon: Download },
      { title: "Reports", url: "/reports", icon: FileBarChart },
      { title: "Integrations", url: "/integrations", icon: Zap },
    ]
  },
  {
    title: "Configuration",
    items: [
      { title: "Settings", url: "/settings", icon: Settings },
      { title: "Strategy Config", url: "/strategy-config", icon: TrendingUp },
      { title: "Notifications", url: "/notifications", icon: Bell },
    ]
  },
  {
    title: "Support",
    items: [
      { title: "Help & Support", url: "/support", icon: HelpCircle },
      { title: "Documentation", url: "/docs", icon: BookOpen },
      { title: "FAQ", url: "/faq", icon: FileText },
    ]
  }
];

const investorItems = [
  { title: "Investor View", url: "/investor/dashboard", icon: Eye },
  { title: "Reports", url: "/investor/reports", icon: FileBarChart },
  { title: "Documentation", url: "/investor/docs", icon: BookOpen },
];

const adminItems = [
  { title: "Admin Panel", url: "/admin", icon: Crown },
  { title: "System Logs", url: "/admin/logs", icon: Database },
  { title: "User Management", url: "/admin/users", icon: Users },
  { title: "Audit Trail", url: "/admin/audit", icon: Shield },
];

export function AppSidebar() {
  const { user, isAdmin } = useAuth();
  const location = useLocation();

  return (
    <Sidebar>
      <SidebarHeader className="border-b p-4">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 flex items-center justify-center">
            <img src="/SVG.png" alt="ArbitraX Logo" className="h-8 w-8" />
          </div>
          <div>
            <h2 className="font-bold text-lg">ArbitraX</h2>
            <p className="text-xs text-muted-foreground">AI Trading Platform</p>
          </div>
        </div>
      </SidebarHeader>

      <SidebarContent>
        {navigationItems.map((section) => (
          <SidebarGroup key={section.title}>
            <SidebarGroupLabel>{section.title}</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {section.items.map((item) => (
                  <SidebarMenuItem key={item.title}>
                    <SidebarMenuButton asChild isActive={location.pathname === item.url}>
                      <Link to={item.url}>
                        <item.icon />
                        <span>{item.title}</span>
                      </Link>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        ))}

        {user?.role === 'investor' && (
          <>
            <SidebarSeparator />
            <SidebarGroup>
              <SidebarGroupLabel>Investor Portal</SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  {investorItems.map((item) => (
                    <SidebarMenuItem key={item.title}>
                      <SidebarMenuButton asChild isActive={location.pathname === item.url}>
                        <Link to={item.url}>
                          <item.icon />
                          <span>{item.title}</span>
                        </Link>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  ))}
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          </>
        )}

        {isAdmin && (
          <>
            <SidebarSeparator />
            <SidebarGroup>
              <SidebarGroupLabel>
                <div className="flex items-center gap-2">
                  Administration
                  <Badge variant="destructive" className="text-xs">Admin</Badge>
                </div>
              </SidebarGroupLabel>
              <SidebarGroupContent>
                <SidebarMenu>
                  {adminItems.map((item) => (
                    <SidebarMenuItem key={item.title}>
                      <SidebarMenuButton asChild isActive={location.pathname === item.url}>
                        <Link to={item.url}>
                          <item.icon />
                          <span>{item.title}</span>
                        </Link>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  ))}
                </SidebarMenu>
              </SidebarGroupContent>
            </SidebarGroup>
          </>
        )}
      </SidebarContent>

      <SidebarFooter className="p-4 border-t">
        <div className="text-xs text-muted-foreground">
          <p>Patricia AI: Active</p>
          <p>Connected: {user?.address.slice(0, 8)}...</p>
        </div>
      </SidebarFooter>
    </Sidebar>
  );
}
