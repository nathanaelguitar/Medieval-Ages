/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Native cloud save, Apple side (docs/CLOUD_SAVE.md): the page posts {op,key,val} to the `oecloud` script message handler (WKScriptMessageHandlerWithReply) and gets a
   plain dictionary back. The store is NSUbiquitousKeyValueStore (iCloud key-value storage: 1 MB total, 1 MB per value, no container, one entitlement). Shared by the
   iPhone/iPad host (ios/OEWebGame.m) and the Mac host (macos/OEMacWebGame.m), which are two targets with ONE bundle id and team, so they read the same store.
   Everything here is compiled only when the build defines OE_CLOUD_KVS=1, which the owner adds together with the iCloud key-value entitlement (the two drafts in release/cloudsave/)
   after enabling the capability on the App ID. Without it the handler is not registered, the page sees no adapter and the feature stays invisible: today's builds are unchanged.
   Only two keys exist (env, env_prev), each a string of at most 900 KB: nothing the page sends can address any other store key. */
#import <Foundation/Foundation.h>

#if OE_CLOUD_KVS
#define OE_CLOUD_MAX_BYTES (900*1024)

static inline BOOL OECloudKeyOK(id key) { return [key isKindOfClass:NSString.class] && ([key isEqualToString:@"env"] || [key isEqualToString:@"env_prev"]); }
static inline NSString *OECloudStoreKey(NSString *key) { return [@"oe.cs1." stringByAppendingString:key]; }

/* The reply for one message. Runs on the main thread; every branch is cheap (KVS reads and writes are local, the system syncs in the background). */
static inline NSDictionary *OECloudHandle(id body) {
    if (![body isKindOfClass:NSDictionary.class]) return @{@"ok":@NO,@"reason":@"bad-message"};
    NSString *op=body[@"op"]; NSUbiquitousKeyValueStore *kvs=NSUbiquitousKeyValueStore.defaultStore;
    if ([op isEqualToString:@"info"]) {
        /* KVS reads and writes work without an iCloud account (they stay on the device and are forwarded after sign-in), so the feature is always "available"; signedIn only
           tells the page to say "Sign in to iCloud to sync". ubiquityIdentityToken is nil when signed out or iCloud is off for this app. */
        BOOL signedIn=NSFileManager.defaultManager.ubiquityIdentityToken!=nil;
        return @{@"ok":@YES,@"kind":@"icloud",@"available":@YES,@"signedIn":@(signedIn),@"reason":@""};
    }
    if (!OECloudKeyOK(body[@"key"])) return @{@"ok":@NO,@"reason":@"bad-key"};
    NSString *sk=OECloudStoreKey(body[@"key"]);
    if ([op isEqualToString:@"get"]) {
        NSString *v=[kvs stringForKey:sk];
        return v?@{@"ok":@YES,@"val":v}:@{@"ok":@YES,@"val":NSNull.null};
    }
    if ([op isEqualToString:@"set"]) {
        NSString *v=body[@"val"];
        if (![v isKindOfClass:NSString.class]) return @{@"ok":@NO,@"reason":@"bad-value"};
        if ([v lengthOfBytesUsingEncoding:NSUTF8StringEncoding]>OE_CLOUD_MAX_BYTES) return @{@"ok":@NO,@"reason":@"quota"};
        [kvs setString:v forKey:sk]; [kvs synchronize];
        return @{@"ok":@YES};
    }
    if ([op isEqualToString:@"remove"]) { [kvs removeObjectForKey:sk]; [kvs synchronize]; return @{@"ok":@YES}; }
    return @{@"ok":@NO,@"reason":@"bad-op"};
}

/* iCloud pushed a change from another device (or reported a quota violation): `changed` runs on the main queue. Returns the observer token to keep. */
static inline id OECloudObserve(void (^changed)(NSString *why)) {
    [NSUbiquitousKeyValueStore.defaultStore synchronize];   /* Apple: call once at launch so the first read sees the latest iCloud value */
    return [NSNotificationCenter.defaultCenter addObserverForName:NSUbiquitousKeyValueStoreDidChangeExternallyNotification object:NSUbiquitousKeyValueStore.defaultStore
        queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *n) {
        NSNumber *reason=n.userInfo[NSUbiquitousKeyValueStoreChangeReasonKey];
        changed(reason.integerValue==NSUbiquitousKeyValueStoreQuotaViolationChange?@"quota":@"external");
    }];
}
#endif
