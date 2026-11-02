/* SPDX-License-Identifier: GPL-3.0-or-later */
#import <Cocoa/Cocoa.h>

typedef void (^OEMacIntroCompletion)(BOOL watched);

@interface OEMacIntroView : NSView
- (instancetype)initWithFrame:(NSRect)frame URL:(NSURL *)url showSkip:(BOOL)showSkip muted:(BOOL)muted completion:(OEMacIntroCompletion)completion;
@end
