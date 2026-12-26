import 'dart:math';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../domain/engine/ludo_engine.dart';
import '../domain/engine/ludo_models.dart';

class GameUiState {
  const GameUiState({
    required this.snapshot,
    this.validMoves = const {},
    this.isControlledRoom = false,
    this.isReconnecting = false,
    this.statusMessage = 'Roll the dice to start!',
    this.roomMode = 'local',
    this.roomCode,
  });

  final GameStateSnapshot snapshot;
  final Set<int> validMoves;
  final bool isControlledRoom;
  final bool isReconnecting;
  final String statusMessage;
  final String roomMode;
  final String? roomCode;

  GameUiState copyWith({
    GameStateSnapshot? snapshot,
    Set<int>? validMoves,
    bool? isControlledRoom,
    bool? isReconnecting,
    String? statusMessage,
  }) =>
      GameUiState(
        snapshot: snapshot ?? this.snapshot,
        validMoves: validMoves ?? this.validMoves,
        isControlledRoom: isControlledRoom ?? this.isControlledRoom,
        isReconnecting: isReconnecting ?? this.isReconnecting,
        statusMessage: statusMessage ?? this.statusMessage,
        roomMode: roomMode,
        roomCode: roomCode,
      );
}

class LocalGameController extends StateNotifier<GameUiState> {
  LocalGameController({String mode = 'local', bool isControlled = false})
      : _rng = Random.secure(),
        super(
          GameUiState(
            snapshot: LudoEngine.createInitialState([
              (playerId: 'p1', color: PlayerColor.red, seatIndex: 0, name: 'Red', isBot: false),
              (playerId: 'p2', color: PlayerColor.green, seatIndex: 1, name: mode == 'vs_computer' ? 'AI Green' : 'Green', isBot: mode == 'vs_computer'),
              (playerId: 'p3', color: PlayerColor.yellow, seatIndex: 2, name: mode == 'vs_computer' ? 'AI Yellow' : 'Yellow', isBot: mode == 'vs_computer'),
              (playerId: 'p4', color: PlayerColor.blue, seatIndex: 3, name: mode == 'vs_computer' ? 'AI Blue' : 'Blue', isBot: mode == 'vs_computer'),
            ]),
            roomMode: mode,
            isControlledRoom: isControlled,
          ),
        );

  final Random _rng;

  void rollDice({int? serverAuthoritativeValue}) {
    final snap = state.snapshot;
    if (snap.turnPhase != TurnPhase.awaitingRoll) return;
    final value = serverAuthoritativeValue ?? (_rng.nextInt(6) + 1);
    final outcome = LudoEngine.applyRoll(snap, snap.currentPlayer.playerId, value);
    final msg = outcome.penaltyTriggered
        ? 'Three 6s penalty! Turn passed.'
        : outcome.validTokenIndices.isEmpty
            ? 'Rolled $value — no legal moves.'
            : 'Rolled $value! Select a glowing token.';
    state = state.copyWith(
      snapshot: snap,
      validMoves: outcome.validTokenIndices.toSet(),
      statusMessage: msg,
    );
  }

  void moveToken(int tokenIndex) {
    final snap = state.snapshot;
    if (snap.turnPhase != TurnPhase.awaitingMove) return;
    final outcome = LudoEngine.applyMove(snap, snap.currentPlayer.playerId, tokenIndex);
    final msg = outcome.gameFinished
        ? 'Game Over! Winner ranked #1.'
        : outcome.capturedTokens.isNotEmpty
            ? 'Captured! Extra turn awarded.'
            : outcome.extraTurnAwarded
                ? 'Extra turn! Roll again.'
                : 'Next turn: ${snap.currentPlayer.displayName}';
    state = state.copyWith(
      snapshot: snap,
      validMoves: const {},
      statusMessage: msg,
    );
  }
}

final localGameProvider = StateNotifierProvider.autoDispose<LocalGameController, GameUiState>(
  (ref) => LocalGameController(),
);
