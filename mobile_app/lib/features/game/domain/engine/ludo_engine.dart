import 'ludo_models.dart';

/// Pure Dart Ludo rules engine mirrored 1:1 with backend/app/domain/ludo_engine.
/// Never import Flutter or Flame in this directory.
class LudoRuleException implements Exception {
  LudoRuleException(this.message);
  final String message;

  @override
  String toString() => 'LudoRuleException: $message';
}

class LudoEngine {
  static const int trackLength = 52;
  static const int homeBasePosition = -1;
  static const int homePathStart = 52;
  static const int finishPosition = 57;
  static const int tokensPerPlayer = 4;

  static const Map<PlayerColor, int> startOffsets = {
    PlayerColor.red: 0,
    PlayerColor.green: 13,
    PlayerColor.yellow: 26,
    PlayerColor.blue: 39,
  };

  static const Set<int> safeGlobalSquares = {0, 8, 13, 21, 26, 34, 39, 47};

  static int? toGlobalSquare(PlayerColor color, int relativePosition) {
    if (relativePosition < 0 || relativePosition >= homePathStart) {
      return null;
    }
    return (startOffsets[color]! + relativePosition) % trackLength;
  }

  static TokenLifecycleState positionToState(int position) {
    if (position == homeBasePosition) return TokenLifecycleState.homeBase;
    if (position >= 0 && position < homePathStart) {
      return TokenLifecycleState.active;
    }
    if (position >= homePathStart && position < finishPosition) {
      return TokenLifecycleState.homePath;
    }
    if (position == finishPosition) return TokenLifecycleState.finished;
    throw LudoRuleException('Invalid token position: $position');
  }

  static bool isPositionSafe(PlayerColor color, int position) {
    if (position == homeBasePosition || position >= homePathStart) return true;
    final globalSq = toGlobalSquare(color, position);
    return globalSq != null && safeGlobalSquares.contains(globalSq);
  }

  static GameStateSnapshot createInitialState(
    List<({String playerId, PlayerColor color, int seatIndex, String name, bool isBot})>
        players, {
    GameRules rules = const GameRules(),
  }) {
    if (players.length < 2 || players.length > 4) {
      throw LudoRuleException('Ludo requires between 2 and 4 players.');
    }
    final sorted = [...players]..sort((a, b) => a.seatIndex.compareTo(b.seatIndex));
    final playerStates = sorted
        .map(
          (p) => PlayerState(
            playerId: p.playerId,
            color: p.color,
            seatIndex: p.seatIndex,
            displayName: p.name,
            isBot: p.isBot,
            tokens: List.generate(
              tokensPerPlayer,
              (idx) => TokenState(playerId: p.playerId, tokenIndex: idx),
            ),
          ),
        )
        .toList();
    return GameStateSnapshot(players: playerStates, rules: rules);
  }

  static int? computeTargetPosition(
    int currentPosition,
    int diceValue,
    GameRules rules,
  ) {
    if (diceValue < 1 || diceValue > 6) {
      throw LudoRuleException('Dice value must be between 1 and 6.');
    }
    if (currentPosition == finishPosition) return null;
    if (currentPosition == homeBasePosition) {
      return diceValue == rules.diceUnlockValue ? 0 : null;
    }
    final target = currentPosition + diceValue;
    return target > finishPosition ? null : target;
  }

  static List<int> getValidMoves(
    GameStateSnapshot state,
    PlayerState player,
    int diceValue,
  ) {
    final valid = <int>[];
    for (final token in player.tokens) {
      if (computeTargetPosition(token.position, diceValue, state.rules) != null) {
        valid.add(token.tokenIndex);
      }
    }
    return valid;
  }

  static RollOutcome applyRoll(
    GameStateSnapshot state,
    String playerId,
    int diceValue,
  ) {
    if (state.turnPhase == TurnPhase.finished) {
      throw LudoRuleException('Game is already finished.');
    }
    if (state.turnPhase != TurnPhase.awaitingRoll) {
      throw LudoRuleException('Cannot roll dice while awaiting a token move.');
    }
    final current = state.currentPlayer;
    if (current.playerId != playerId) {
      throw LudoRuleException("It is not this player's turn.");
    }
    state.lastDiceValue = diceValue;
    if (diceValue == 6) {
      current.sixesRolled += 1;
      state.consecutiveSixes += 1;
    } else {
      state.consecutiveSixes = 0;
    }

    if (state.rules.threeSixesPenalty && state.consecutiveSixes >= 3) {
      state.consecutiveSixes = 0;
      state.lastDiceValue = null;
      _advanceTurn(state);
      return RollOutcome(
        diceValue: diceValue,
        validTokenIndices: const [],
        penaltyTriggered: true,
        turnAdvanced: true,
        nextPlayerId: state.currentPlayer.playerId,
        turnPhase: state.turnPhase,
      );
    }

    final valid = getValidMoves(state, current, diceValue);
    if (valid.isEmpty) {
      state.consecutiveSixes = 0;
      _advanceTurn(state);
      return RollOutcome(
        diceValue: diceValue,
        validTokenIndices: const [],
        penaltyTriggered: false,
        turnAdvanced: true,
        nextPlayerId: state.currentPlayer.playerId,
        turnPhase: state.turnPhase,
      );
    }

    state.turnPhase = TurnPhase.awaitingMove;
    return RollOutcome(
      diceValue: diceValue,
      validTokenIndices: valid,
      penaltyTriggered: false,
      turnAdvanced: false,
      nextPlayerId: current.playerId,
      turnPhase: state.turnPhase,
    );
  }

  static MoveOutcome applyMove(
    GameStateSnapshot state,
    String playerId,
    int tokenIndex,
  ) {
    if (state.turnPhase != TurnPhase.awaitingMove) {
      throw LudoRuleException('Cannot move token before rolling the dice.');
    }
    final current = state.currentPlayer;
    if (current.playerId != playerId) {
      throw LudoRuleException("It is not this player's turn.");
    }
    final diceValue = state.lastDiceValue;
    if (diceValue == null) {
      throw LudoRuleException('No active dice value for this turn.');
    }

    final token = current.tokens[tokenIndex];
    final fromPos = token.position;
    final targetPos = computeTargetPosition(fromPos, diceValue, state.rules);
    if (targetPos == null) {
      throw LudoRuleException('Selected token cannot move with this roll.');
    }

    token.position = targetPos;
    token.state = positionToState(targetPos);
    token.isSafe = isPositionSafe(current.color, targetPos);
    final reachedHome = token.state == TokenLifecycleState.finished;

    final captured = <CapturedTokenRef>[];
    final destGlobal = toGlobalSquare(current.color, targetPos);
    if (destGlobal != null && !token.isSafe) {
      for (final other in state.players) {
        if (other.playerId == current.playerId) continue;
        for (final otherTok in other.tokens) {
          if (otherTok.state != TokenLifecycleState.active || otherTok.isSafe) {
            continue;
          }
          if (toGlobalSquare(other.color, otherTok.position) == destGlobal) {
            captured.add(
              CapturedTokenRef(
                playerId: other.playerId,
                tokenIndex: otherTok.tokenIndex,
                fromPosition: otherTok.position,
              ),
            );
            otherTok.position = homeBasePosition;
            otherTok.state = TokenLifecycleState.homeBase;
            otherTok.isSafe = true;
            current.capturesCount += 1;
          }
        }
      }
    }

    int? playerRank;
    if (current.hasFinished && current.rank == null) {
      playerRank = state.rankings.length + 1;
      current.rank = playerRank;
      state.rankings.add(current.playerId);
    }

    final unfinished = state.players.where((p) => p.rank == null).toList();
    final gameFinished = unfinished.length <= 1;
    if (gameFinished) {
      if (unfinished.length == 1) {
        final last = unfinished.first;
        last.rank = state.rankings.length + 1;
        state.rankings.add(last.playerId);
      }
      state.turnPhase = TurnPhase.finished;
      return MoveOutcome(
        playerId: current.playerId,
        tokenIndex: tokenIndex,
        fromPosition: fromPos,
        toPosition: targetPos,
        newState: token.state,
        capturedTokens: captured,
        reachedHome: reachedHome,
        extraTurnAwarded: false,
        playerFinishedRank: playerRank,
        gameFinished: true,
        nextPlayerId: current.playerId,
        turnPhase: TurnPhase.finished,
      );
    }

    var extraTurn = false;
    if (!current.hasFinished) {
      if (diceValue == 6 && state.rules.extraTurnOnSix) extraTurn = true;
      if (captured.isNotEmpty && state.rules.extraTurnOnCapture) extraTurn = true;
      if (reachedHome && state.rules.extraTurnOnHome) extraTurn = true;
    }

    state.lastDiceValue = null;
    if (extraTurn) {
      state.turnPhase = TurnPhase.awaitingRoll;
      state.turnNumber += 1;
    } else {
      state.consecutiveSixes = 0;
      _advanceTurn(state);
    }

    return MoveOutcome(
      playerId: current.playerId,
      tokenIndex: tokenIndex,
      fromPosition: fromPos,
      toPosition: targetPos,
      newState: token.state,
      capturedTokens: captured,
      reachedHome: reachedHome,
      extraTurnAwarded: extraTurn,
      playerFinishedRank: playerRank,
      gameFinished: false,
      nextPlayerId: state.currentPlayer.playerId,
      turnPhase: state.turnPhase,
    );
  }

  static void _advanceTurn(GameStateSnapshot state) {
    final total = state.players.length;
    for (var offset = 1; offset <= total; offset++) {
      final candidate = (state.currentPlayerIndex + offset) % total;
      if (state.players[candidate].rank == null) {
        state.currentPlayerIndex = candidate;
        state.turnNumber += 1;
        state.turnPhase = TurnPhase.awaitingRoll;
        return;
      }
    }
    state.turnPhase = TurnPhase.finished;
  }
}
