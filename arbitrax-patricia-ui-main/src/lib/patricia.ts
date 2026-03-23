export interface PatriciaDecision {
  timestamp: Date;
  fromStrategy: string;
  toStrategy: string;
  trigger: string;
  confidence: number;
  volatility: number;
  sentiment: number;
  roi: number;
}

export interface StrategyWeights {
  oliver: number;
  liam: number;
  sophie: number;
  freya: number;
  nigel: number;
  deborah: number;
  theo: number;
  statarb: number;
  aioverride: number;
}

export interface PatriciaState {
  activeStrategy: string;
  confidence: number;
  lastDecision: PatriciaDecision | null;
  decisions: PatriciaDecision[];
  isActive: boolean;
}

export class PatriciaAI {
  private weights: StrategyWeights = {
    oliver: 0.15,
    liam: 0.12,
    sophie: 0.10,
    freya: 0.13,
    nigel: 0.11,
    deborah: 0.12,
    theo: 0.14,
    statarb: 0.08,
    aioverride: 0.05
  };

  private state: PatriciaState = {
    activeStrategy: 'oliver',
    confidence: 0.85,
    lastDecision: null,
    decisions: [],
    isActive: true
  };

  analyzeMarketConditions(volatility: number, sentiment: number, roi: number): string {
    // Simulate Patricia's decision-making logic
    const conditions = {
      highVolatility: volatility > 0.7,
      bullishSentiment: sentiment > 0.6,
      profitableROI: roi > 0.02
    };

    if (conditions.highVolatility && conditions.profitableROI) {
      return volatility > 0.85 ? 'nigel' : 'freya'; // Breakout or Mean Reversion
    }

    if (conditions.bullishSentiment && sentiment > 0.8) {
      return 'theo'; // Sentiment strategy
    }

    if (roi > 0.05) {
      return Math.random() > 0.5 ? 'oliver' : 'liam'; // Arbitrage strategies
    }

    if (volatility < 0.3) {
      return 'sophie'; // Grid trading in low volatility
    }

    return 'deborah'; // Default to Supertrend
  }

  makeDecision(volatility: number, sentiment: number, roi: number): PatriciaDecision {
    const newStrategy = this.analyzeMarketConditions(volatility, sentiment, roi);
    const confidence = Math.min(0.95, 0.7 + (Math.abs(sentiment - 0.5) * 0.5));
    
    const decision: PatriciaDecision = {
      timestamp: new Date(),
      fromStrategy: this.state.activeStrategy,
      toStrategy: newStrategy,
      trigger: this.generateTriggerReason(volatility, sentiment, roi),
      confidence,
      volatility,
      sentiment,
      roi
    };

    this.state.activeStrategy = newStrategy;
    this.state.confidence = confidence;
    this.state.lastDecision = decision;
    this.state.decisions.unshift(decision);

    // Keep only last 100 decisions
    if (this.state.decisions.length > 100) {
      this.state.decisions = this.state.decisions.slice(0, 100);
    }

    return decision;
  }

  private generateTriggerReason(volatility: number, sentiment: number, roi: number): string {
    if (volatility > 0.8) return "High market volatility detected";
    if (sentiment > 0.8) return "Strong bullish sentiment";
    if (sentiment < 0.2) return "Bearish sentiment shift";
    if (roi > 0.05) return "High profit opportunity identified";
    if (volatility < 0.2) return "Low volatility environment";
    return "Market condition analysis";
  }

  getState(): PatriciaState {
    return { ...this.state };
  }

  toggleActive(): boolean {
    this.state.isActive = !this.state.isActive;
    return this.state.isActive;
  }

  updateWeights(newWeights: Partial<StrategyWeights>): void {
    this.weights = { ...this.weights, ...newWeights };
  }

  getWeights(): StrategyWeights {
    return { ...this.weights };
  }

  generateLiveFeed(): string[] {
    const feeds = [
      "Patricia analyzing market sentiment...",
      "Oliver scanning cross-exchange arbitrage opportunities",
      "Theo processing social media sentiment data",
      "Freya detecting mean reversion signals",
      "Nigel identifying breakout patterns",
      "Sophie optimizing grid trading parameters",
      "Liam calculating triangular arbitrage profits",
      "Deborah analyzing supertrend indicators",
      "StatArb running statistical analysis",
      "Patricia recommending strategy switch to optimize profits"
    ];
    
    return feeds.sort(() => Math.random() - 0.5).slice(0, 3);
  }
}

export const patricia = new PatriciaAI();
