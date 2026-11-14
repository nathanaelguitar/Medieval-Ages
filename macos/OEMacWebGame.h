/* SPDX-License-Identifier: GPL-3.0-or-later */
#import <Cocoa/Cocoa.h>

@interface OEMacWebGame : NSObject
@property(nonatomic,readonly,getter=isRunning) BOOL running;
- (void)startInView:(NSView *)host;
- (void)stop;
- (void)setActive:(BOOL)active;
- (void)introFinished;
- (void)setIntroActive:(BOOL)active;
- (void)focusGame;
- (void)showControls;
- (void)selectArmy;
- (void)lookAtSelection;
- (void)attackNearest;
- (void)togglePause;
@end
