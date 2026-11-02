/* SPDX-License-Identifier: GPL-3.0-or-later */
#import "OEMacIntroView.h"
#import <AVFoundation/AVFoundation.h>

@interface OEMacIntroView ()
@property(nonatomic,strong) AVPlayer *player;
@property(nonatomic,strong) AVPlayerLayer *playerLayer;
@property(nonatomic,strong) NSButton *skipButton;
@property(nonatomic,copy) OEMacIntroCompletion completion;
@property(nonatomic,strong) id endObserver;
@property(nonatomic,strong) id failureObserver;
@property(nonatomic) BOOL finished;
@property(nonatomic) BOOL acceptsSkip;
@end

@implementation OEMacIntroView

- (instancetype)initWithFrame:(NSRect)frame URL:(NSURL *)url showSkip:(BOOL)showSkip muted:(BOOL)muted completion:(OEMacIntroCompletion)completion {
    self=[super initWithFrame:frame];
    if (!self) return nil;
    self.wantsLayer=YES;
    self.layer.backgroundColor=NSColor.blackColor.CGColor;
    self.autoresizingMask=NSViewWidthSizable|NSViewHeightSizable;
    self.completion=completion;
    self.acceptsSkip=showSkip;

    self.player=[AVPlayer playerWithURL:url];
    self.player.muted=muted;
    self.playerLayer=[AVPlayerLayer playerLayerWithPlayer:self.player];
    self.playerLayer.videoGravity=AVLayerVideoGravityResizeAspect;
    self.playerLayer.frame=self.bounds;
    self.playerLayer.autoresizingMask=kCALayerWidthSizable|kCALayerHeightSizable;
    [self.layer addSublayer:self.playerLayer];

    if (showSkip) {
        self.skipButton=[NSButton buttonWithTitle:@"SKIP  ›" target:self action:@selector(skip:)];
        self.skipButton.bordered=NO;
        self.skipButton.font=[NSFont fontWithName:@"Palatino-Bold" size:14]?:[NSFont boldSystemFontOfSize:14];
        self.skipButton.contentTintColor=[NSColor colorWithRed:0.89 green:0.76 blue:0.48 alpha:1];
        self.skipButton.wantsLayer=YES;
        self.skipButton.layer.backgroundColor=[NSColor colorWithWhite:0 alpha:0.52].CGColor;
        self.skipButton.layer.cornerRadius=18;
        self.skipButton.layer.borderWidth=1;
        self.skipButton.layer.borderColor=[NSColor colorWithRed:0.89 green:0.76 blue:0.48 alpha:0.55].CGColor;
        self.skipButton.translatesAutoresizingMaskIntoConstraints=NO;
        [self addSubview:self.skipButton];
        [NSLayoutConstraint activateConstraints:@[
            [self.skipButton.trailingAnchor constraintEqualToAnchor:self.trailingAnchor constant:-18],
            [self.skipButton.bottomAnchor constraintEqualToAnchor:self.bottomAnchor constant:-16],
            [self.skipButton.heightAnchor constraintEqualToConstant:36]
        ]];
    }

    __weak typeof(self) weakSelf=self;
    self.endObserver=[NSNotificationCenter.defaultCenter addObserverForName:AVPlayerItemDidPlayToEndTimeNotification
        object:self.player.currentItem queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note) {
        (void)note; [weakSelf finishWatched:YES];
    }];
    self.failureObserver=[NSNotificationCenter.defaultCenter addObserverForName:AVPlayerItemFailedToPlayToEndTimeNotification
        object:self.player.currentItem queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note) {
        NSLog(@"Medieval Ages Mac: intro playback failed: %@",note.userInfo[AVPlayerItemFailedToPlayToEndTimeErrorKey]);
        [weakSelf finishWatched:NO];
    }];
    [self.player play];
    return self;
}

- (BOOL)acceptsFirstResponder { return YES; }
- (BOOL)acceptsFirstMouse:(NSEvent *)event { (void)event; return self.acceptsSkip; }

- (void)layout {
    [super layout];
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    self.playerLayer.frame=self.bounds;
    [CATransaction commit];
}

- (void)skip:(id)sender { (void)sender; [self finishWatched:NO]; }
- (void)mouseDown:(NSEvent *)event { (void)event; if (self.acceptsSkip) [self finishWatched:NO]; }

- (void)keyDown:(NSEvent *)event {
    if (self.acceptsSkip && (event.keyCode==53 || event.keyCode==36 || event.keyCode==49)) {
        [self finishWatched:NO]; return;
    }
    /* The native intro owns focus until it ends. Swallow game keys rather than letting AppKit beep. */
}

- (void)finishWatched:(BOOL)watched {
    if (self.finished) return;
    self.finished=YES;
    [NSNotificationCenter.defaultCenter removeObserver:self.endObserver];
    self.endObserver=nil;
    [NSNotificationCenter.defaultCenter removeObserver:self.failureObserver];
    self.failureObserver=nil;
    [self.player pause];
    OEMacIntroCompletion done=self.completion;
    self.completion=nil;
    if (done) done(watched);
}

- (void)dealloc {
    if (_endObserver) [NSNotificationCenter.defaultCenter removeObserver:_endObserver];
    if (_failureObserver) [NSNotificationCenter.defaultCenter removeObserver:_failureObserver];
}
@end
