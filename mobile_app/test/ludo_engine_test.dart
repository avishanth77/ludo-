import 'package:flutter_test/flutter_test.dart';
import 'package:ludo_mobile/features/game/domain/engine/ludo_engine.dart';
import 'package:ludo_mobile/features/game/domain/engine/ludo_models.dart';

void main() {
  group('Pure Dart LudoEngine', () {
    test('unlock requires 6', () {
      const rules = GameRules();
      expect(LudoEngine.computeTargetPosition(-1, 5, rules), isNull);
      expect(LudoEngine.computeTargetPosition(-1, 6, rules), equals(0));
    });

    test('exact finish allowed, overshoot rejected', () {
      const rules = GameRules();
      expect(LudoEngine.computeTargetPosition(54, 3, rules), equals(57));
      expect(LudoEngine.computeTargetPosition(54, 4, rules), isNull);
    });

    test('capture on non-safe square awards extra turn', () {
      final state = LudoEngine.createInitialState([
        (playerId: 'p1', color: PlayerColor.red, seatIndex: 0, name: 'Red', isBot: false),
        (playerId: 'p2', color: PlayerColor.green, seatIndex: 1, name: 'Green', isBot: false),
      ]);
      state.players[0].tokens[0]
        ..position = 10
        ..state = TokenLifecycleState.active
        ..isSafe = false;
      state.players[1].tokens[0]
        ..position = 2
        ..state = TokenLifecycleState.active
        ..isSafe = false;

      LudoEngine.applyRoll(state, 'p1', 5);
      final move = LudoEngine.applyMove(state, 'p1', 0);

      expect(move.capturedTokens, hasLength(1));
      expect(move.extraTurnAwarded, isTrue);
      expect(state.players[1].tokens[0].position, equals(-1));
    });

    test('three consecutive sixes trigger penalty skip', () {
      final state = LudoEngine.createInitialState([
        (playerId: 'p1', color: PlayerColor.red, seatIndex: 0, name: 'Red', isBot: false),
        (playerId: 'p2', color: PlayerColor.green, seatIndex: 1, name: 'Green', isBot: false),
      ]);
      LudoEngine.applyRoll(state, 'p1', 6);
      LudoEngine.applyMove(state, 'p1', 0);
      LudoEngine.applyRoll(state, 'p1', 6);
      LudoEngine.applyMove(state, 'p1', 1);
      final roll3 = LudoEngine.applyRoll(state, 'p1', 6);

      expect(roll3.penaltyTriggered, isTrue);
      expect(roll3.nextPlayerId, equals('p2'));
    });
  });
}
