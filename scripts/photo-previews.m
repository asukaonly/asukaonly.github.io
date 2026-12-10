#import <CoreImage/CoreImage.h>
#import <Foundation/Foundation.h>
#import <ImageIO/ImageIO.h>

static CIImage *readPhoto(NSURL *file, BOOL expand) {
    return [CIImage imageWithContentsOfURL:file options:@{
        kCIImageApplyOrientationProperty: @YES, kCIImageExpandToHDR: @(expand)
    }];
}

static BOOL hasMap(NSURL *file, CFStringRef kind) {
    CGImageSourceRef source = CGImageSourceCreateWithURL((__bridge CFURLRef)file, NULL);
    if (!source) return NO;
    NSDictionary *map = CFBridgingRelease(CGImageSourceCopyAuxiliaryDataInfoAtIndex(source, 0, kind));
    CFRelease(source);
    return [map[(__bridge NSString *)kCGImageAuxiliaryDataInfoData] length] > 0;
}

// ImageIO also reports older Apple XMP gain maps as ISO. Browsers look for
// the ISO 21496-1 APP2 declaration in the primary JPEG before decoding the map.
static BOOL declaresISOGainMap(NSURL *file) {
    NSData *jpeg = [NSData dataWithContentsOfURL:file options:NSDataReadingMappedIfSafe error:nil];
    const uint8_t *bytes = jpeg.bytes;
    static const char identifier[] = "urn:iso:std:iso:ts:21496:-1";
    if (jpeg.length < 2 || bytes[0] != 0xff || bytes[1] != 0xd8) return NO;
    for (NSUInteger i = 2; i + 4 <= jpeg.length; ) {
        if (bytes[i] != 0xff) return NO;
        uint8_t marker = bytes[i + 1];
        if (marker == 0xda || marker == 0xd9) break;
        NSUInteger length = (bytes[i + 2] << 8) | bytes[i + 3];
        if (length < 2 || length > jpeg.length - i - 2) return NO;
        if (marker == 0xe2 && length >= 2 + sizeof(identifier) + 4 &&
            memcmp(bytes + i + 4, identifier, sizeof(identifier)) == 0) return YES;
        i += 2 + length;
    }
    return NO;
}

static CIImage *resize(CIImage *image, CGFloat scale, CGRect bounds) {
    CIImage *scaled = [image imageByApplyingFilter:@"CILanczosScaleTransform" withInputParameters:@{
        kCIInputScaleKey: @(scale), kCIInputAspectRatioKey: @1
    }];
    return [[scaled imageByCroppingToRect:bounds] imageBySettingProperties:@{}];
}

int main(int argc, const char **argv) {
    @autoreleasepool {
        if (argc != 3) return 1;
        NSURL *input = [NSURL fileURLWithPath:@(argv[1])];
        NSURL *directory = [NSURL fileURLWithPath:@(argv[2]) isDirectory:YES];
        CIImage *base = readPhoto(input, NO), *expanded = readPhoto(input, YES);
        if (!base || !expanded) { NSLog(@"Cannot decode %@", input.path); return 1; }
        BOOL hdr = expanded.contentHeadroom > 1;
        if (!hdr && (hasMap(input, kCGImageAuxiliaryDataTypeISOGainMap) ||
                     hasMap(input, kCGImageAuxiliaryDataTypeHDRGainMap))) {
            NSLog(@"Could not decode HDR headroom in %@", input.path);
            return 1;
        }
        BOOL png = !hdr && [input.pathExtension.lowercaseString isEqualToString:@"png"];
        CGFloat width = base.extent.size.width, height = base.extent.size.height;
        NSUInteger longEdge = MAX(width, height);
        CIContext *context = [CIContext contextWithOptions:nil];
        CGColorSpaceRef color = CGColorSpaceCreateWithName(kCGColorSpaceDisplayP3);
        NSMutableArray *variants = [NSMutableArray array];
        for (NSNumber *target in @[@960, @1920]) {
            NSUInteger edge = MIN(target.unsignedIntegerValue, longEdge);
            CGFloat scale = edge / (CGFloat)longEdge;
            CGRect bounds = CGRectMake(0, 0, MAX(1, round(width * scale)), MAX(1, round(height * scale)));
            NSString *name = [NSString stringWithFormat:@"%lu.%@", (unsigned long)edge, png ? @"png" : @"jpg"];
            NSURL *output = [directory URLByAppendingPathComponent:name];
            CIImage *preview = resize(base, scale, bounds);
            NSMutableDictionary *options = [@{
                (__bridge NSString *)kCGImageDestinationLossyCompressionQuality: @0.78
            } mutableCopy];
            if (hdr) options[kCIImageRepresentationHDRImage] =
                [resize(expanded, scale, bounds) imageBySettingContentHeadroom:expanded.contentHeadroom];
            NSError *error = nil;
            BOOL saved = png
                ? [context writePNGRepresentationOfImage:preview toURL:output format:kCIFormatRGBA8 colorSpace:color options:@{} error:&error]
                : [context writeJPEGRepresentationOfImage:preview toURL:output colorSpace:color options:options error:&error];
            if (!saved || (hdr && (!declaresISOGainMap(output) ||
                                   !hasMap(output, kCGImageAuxiliaryDataTypeISOGainMap) ||
                                   readPhoto(output, YES).contentHeadroom <= 1))) {
                NSLog(@"Preview write or HDR verification failed for %@ at %lu px (HDR requires an ISO 21496-1 JPEG): %@", input.path, (unsigned long)edge, error);
                return 1;
            }
            [variants addObject:@{@"file":name, @"width":@((NSUInteger)bounds.size.width)}];
            if (edge == longEdge) break;
        }
        CGColorSpaceRelease(color);
        NSDictionary *result = @{@"width":@((NSUInteger)width), @"height":@((NSUInteger)height), @"variants":variants};
        NSData *json = [NSJSONSerialization dataWithJSONObject:result options:0 error:nil];
        fwrite(json.bytes, 1, json.length, stdout);
        return 0;
    }
}
