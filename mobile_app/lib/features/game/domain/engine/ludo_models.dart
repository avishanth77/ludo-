/// Pure Dart models for the Ludo engine (ZERO Flutter or Flame imports).

enum PlayerColor { red, green, yellow, blue }

enum TokenLifecycleState { homeBase, active, homePath, finished }

enum TurnPhase { awaitingRoll, awaitingMove, finished }

class GameRules {
  const GameRules({
    this.diceUnlockValue = 6,
    this.extraTurnOnSix = true,
    this.extraTurnOnCapture = true,
    this.extraTurnOnHome = true,
    this.threeSixesPenalty = true,
    this.allowSafeZoneStacking = true,
  });

  final int diceUnlockValue;
  final bool extraTurnOnSix;
  final bool extraTurnOnCapture;
  final bool extraTurnOnHome;
  final bool threeSixesPenalty;
  final bool allowSafeZoneStacking;
}

class TokenState {
  TokenState({
    required this.playerId,
    required this.tokenIndex,
    this.position = -1,
    this.state = TokenLifecycleState.homeBase,
    this.isSafe = true,
  });

  final String playerId;
  final int tokenIndex;
  int position;
  TokenLifecycleState state;
  bool isSafe;
}

class PlayerState {
  PlayerState({
    required this.playerId,
    required this.color,
    required this.seatIndex,
    required this.tokens,
    this.isBot = false,
    this.displayName = '',
    this.capturesCount = 0,
    this.sixesRolled = 0,
    this.rank,
  });

  final String playerId;
  final PlayerColor color;
  final int seatIndex;
  final List<TokenState> tokens;
  final bool isBot;
  final String displayName;
  int capturesCount;
  int sixesRolled;
  int? rank;

  bool get hasFinished =>
      tokens.every((t) => t.state == TokenLifecycleState.finished);

  int get finishedCount =>
      tokens.where((t) => t.state == TokenLifecycleState.finished).length;
}

class GameStateSnapshot {
  GameStateSnapshot({
    required this.players,
    this.currentPlayerIndex = 0,
    this.turnNumber = 1,
    this.turnPhase = TurnPhase.awaitingRoll,
    this.consecutiveSixes = 0,
    this.lastDiceValue,
    List<String>? rankings,
    this.rules = const GameRules(),
  }) : rankings = rankings ?? [];

  final List<PlayerState> players;
  int currentPlayerIndex;
  int turnNumber;
  TurnPhase turnPhase;
  int consecutiveSixes;
  int? lastDiceValue;
  final List<String> rankings;
  final GameRules rules;

  PlayerState get currentPlayer => players[currentPlayerIndex];
}

class RollOutcome {
  const RollOutcome({
    required this.diceValue,
    required this.validTokenIndices,
    required this.penaltyTriggered,
    required this.turnAdvanced,
    required this.nextPlayerId,
    required this.turnPhase,
  });

  final int diceValue;
  final List<int> validTokenIndices;
  final bool penaltyTriggered;
  final bool turnAdvanced;
  final String nextPlayerId;
  final TurnPhase turnPhase;
}

class CapturedTokenRef {
  const CapturedTokenRef({
    required this.playerId,
    required this.tokenIndex,
    required this.fromPosition,
  });

  final String playerId;
  final int tokenIndex;
  final int fromPosition;
}

class MoveOutcome {
  const MoveOutcome({
    required this.playerId,
    required this.tokenIndex,
    required this.fromPosition,
    required this.toPosition,
    required this.newState,
    required this.capturedTokens,
    required this.reachedHome,
    required this.extraTurnAwarded,
    required this.playerFinishedRank,
    required this.gameFinished,
    required this.nextPlayerId,
    required this.turnPhase,
  });

  final String playerId;
  final int tokenIndex;
  final int fromPosition;
  final int toPosition;
  final TokenLifecycleState newState;
  final List<CapturedTokenRef> capturedTokens;
  final bool reachedHome;
  final bool extraTurnAwarded;
  final int? playerFinishedRank;
  final bool gameFinished;
  final String nextPlayerId;
  final TurnPhase turnPhase;
}
