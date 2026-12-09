import Phaser from 'phaser';
import { gameConfig } from './game/config';
import { initVisibleViewportSync } from './game/visibleViewport';
import { bootstrapGameSave } from './game/save/SaveManager';
import { initPwaInstallPrompt, registerServiceWorker } from './pwa/installPrompt';
import './styles.css';

bootstrapGameSave();
void registerServiceWorker();
initPwaInstallPrompt();

const game = new Phaser.Game(gameConfig);
initVisibleViewportSync(game);
