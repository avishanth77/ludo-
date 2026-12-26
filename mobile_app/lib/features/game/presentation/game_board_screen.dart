import 'package:flame/game.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../app/theme.dart';
import '../domain/engine/ludo_models.dart';
import '../flame/ludo_board_game.dart';
import 'game_controller.dart';

/// Screen 9: Ludo Game Board (Flame canvas + dice roller + persistent Controlled Room badge).
class GameBoardScreen extends ConsumerStatefulWidget {
  const GameBoardScreen({
    super.key,
    this.mode = 'local',
    this.isControlled = false,
  });

  final String mode;
  final bool isControlled;

  @override
  ConsumerState<GameBoardScreen> createState() => _GameBoardScreenState();
}

class _GameBoardScreenState extends ConsumerState<GameBoardScreen> {
  late final LudoBoardGame _boardGame;

  @override
  void initState() {
    super.initState();
    _boardGame = LudoBoardGame(
      onTokenTap: (_, tokenIndex) {
        ref.read(localGameProvider.notifier).moveToken(tokenIndex);
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final uiState = ref.watch(localGameProvider);
    _boardGame.syncState(uiState.snapshot, uiState.validMoves);
    final current = uiState.snapshot.currentPlayer;
    final showControlledBanner = widget.isControlled || uiState.isControlledRoom;

    return Scaffold(
      appBar: AppBar(
        title: Text(showControlledBanner ? 'Controlled Ludo Match' : 'Ludo Match'),
        actions: [
          if (showControlledBanner)
            Container(
              margin: const EdgeInsets.only(right: 12),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
              decoration: BoxDecoration(
                color: LudoTokens.controlledWarning.withValues(alpha: 0.2),
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: LudoTokens.controlledWarning),
              ),
              child: const Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(Icons.shield_outlined, size: 16, color: LudoTokens.controlledWarning),
                  SizedBox(width: 4),
                  Text(
                    'CONTROLLED ROOM',
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.bold,
                      color: LudoTokens.controlledWarning,
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
      body: Column(
        children: [
          if (uiState.isReconnecting)
            Container(
              width: double.infinity,
              color: Colors.amber.shade900,
              padding: const EdgeInsets.all(8),
              child: const Text(
                'Reconnecting to server...',
                textAlign: TextAlign.center,
              ),
            ),
          Expanded(
            child: Padding(
              padding: const EdgeInsets.all(8),
              child: GameWidget(game: _boardGame),
            ),
          ),
          Container(
            padding: const EdgeInsets.all(16),
            decoration: const BoxDecoration(
              color: LudoTokens.cardDark,
              borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
            ),
            child: SafeArea(
              top: false,
              child: Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          'Turn: ${current.displayName}',
                          style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                        ),
                        const SizedBox(height: 4),
                        Text(uiState.statusMessage, style: const TextStyle(color: Colors.white70)),
                      ],
                    ),
                  ),
                  const SizedBox(width: 12),
                  if (uiState.snapshot.turnPhase == TurnPhase.finished)
                    ElevatedButton(
                      onPressed: () => context.go('/results'),
                      child: const Text('View Results'),
                    )
                  else
                    ElevatedButton.icon(
                      onPressed: uiState.snapshot.turnPhase == TurnPhase.awaitingRoll
                          ? () => ref.read(localGameProvider.notifier).rollDice()
                          : null,
                      icon: const Icon(Icons.casino),
                      label: Text(
                        uiState.snapshot.lastDiceValue == null
                            ? 'Roll Dice'
                            : 'Dice: ${uiState.snapshot.lastDiceValue}',
                      ),
                    ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
