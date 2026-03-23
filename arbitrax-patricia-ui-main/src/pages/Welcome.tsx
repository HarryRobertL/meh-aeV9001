import { useState } from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Bot, Shield, TrendingUp, Zap, Check } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

const Welcome = () => {
  const [currentStep, setCurrentStep] = useState(0);
  const navigate = useNavigate();

  const steps = [
    {
      title: "Welcome to ArbitraX",
      description: "Your AI-powered trading automation platform",
      icon: Bot,
      content: (
        <div className="space-y-4">
          <p>ArbitraX uses advanced AI to optimize your trading strategies across multiple exchanges and markets.</p>
          <div className="grid gap-3">
            <div className="flex items-center gap-2">
              <Check className="h-4 w-4 text-green-600" />
              <span className="text-sm">10 AI-powered trading strategies</span>
            </div>
            <div className="flex items-center gap-2">
              <Check className="h-4 w-4 text-green-600" />
              <span className="text-sm">Cross-exchange arbitrage</span>
            </div>
            <div className="flex items-center gap-2">
              <Check className="h-4 w-4 text-green-600" />
              <span className="text-sm">Real-time risk management</span>
            </div>
          </div>
        </div>
      )
    },
    {
      title: "Meet Patricia AI",
      description: "Your intelligent strategy manager",
      icon: Bot,
      content: (
        <div className="space-y-4">
          <p>Patricia is our advanced AI that monitors market conditions and automatically switches between trading strategies to maximize your profits.</p>
          <div className="bg-blue-50 p-4 rounded-lg">
            <h4 className="font-medium mb-2">How Patricia Works:</h4>
            <ul className="text-sm space-y-1">
              <li>• Analyzes market volatility and sentiment</li>
              <li>• Evaluates strategy performance in real-time</li>
              <li>• Automatically switches to optimal strategies</li>
              <li>• Manages risk across all trading operations</li>
            </ul>
          </div>
        </div>
      )
    },
    {
      title: "Security First",
      description: "Your assets and data are protected",
      icon: Shield,
      content: (
        <div className="space-y-4">
          <p>We prioritize security with industry-leading practices to protect your investments.</p>
          <div className="grid gap-3">
            <div className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-blue-600" />
              <span className="text-sm">Encrypted wallet connections</span>
            </div>
            <div className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-blue-600" />
              <span className="text-sm">Multi-signature security</span>
            </div>
            <div className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-blue-600" />
              <span className="text-sm">Real-time monitoring</span>
            </div>
          </div>
        </div>
      )
    }
  ];

  const nextStep = () => {
    if (currentStep < steps.length - 1) {
      setCurrentStep(currentStep + 1);
    } else {
      navigate('/dashboard');
    }
  };

  const prevStep = () => {
    if (currentStep > 0) {
      setCurrentStep(currentStep - 1);
    }
  };

  const step = steps[currentStep];
  const Icon = step.icon;

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-purple-50 p-4">
      <Card className="w-full max-w-2xl">
        <CardHeader className="text-center">
          <div className="mx-auto w-16 h-16 rounded-2xl flex items-center justify-center mb-4">
            <img src="/SVG.png" alt="ArbitraX Logo" className="h-16 w-16" />
          </div>
          <CardTitle className="text-2xl font-ubuntu font-medium">{step.title}</CardTitle>
          <CardDescription>{step.description}</CardDescription>
        </CardHeader>
        
        <CardContent className="space-y-6">
          {step.content}
          
          {/* Progress */}
          <div className="flex justify-center gap-2">
            {steps.map((_, index) => (
              <div
                key={index}
                className={`w-2 h-2 rounded-full ${
                  index === currentStep ? 'bg-blue-600' : 'bg-gray-300'
                }`}
              />
            ))}
          </div>
          
          {/* Navigation */}
          <div className="flex justify-between">
            <Button
              variant="outline"
              onClick={prevStep}
              disabled={currentStep === 0}
            >
              Previous
            </Button>
            <Button onClick={nextStep}>
              {currentStep === steps.length - 1 ? 'Get Started' : 'Next'}
            </Button>
          </div>
          
          <div className="text-center">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => navigate('/dashboard')}
            >
              Skip tutorial
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default Welcome;
