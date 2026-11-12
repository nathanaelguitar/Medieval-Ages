/* SPDX-License-Identifier: GPL-3.0-or-later */
#import <UIKit/UIKit.h>

@interface OEWebGame : NSObject
@property(nonatomic,readonly,getter=isRunning) BOOL running;
- (void)startInView:(UIView *)host;
- (void)stop;
- (void)setActive:(BOOL)active;
/* Tell the page the native intro film has finished (it starts the title music). */
- (void)introFinished:(BOOL)skipped seconds:(double)seconds;
@end
