import AVFoundation
import CoreText
import Foundation
import ImageIO

struct ComparisonError: LocalizedError {
    let description: String
    var errorDescription: String? { description }

    init(_ description: String) {
        self.description = description
    }
}

func numberedFrames(in directory: String) throws -> [URL] {
    let root = URL(fileURLWithPath: directory, isDirectory: true)
    let files = try FileManager.default.contentsOfDirectory(at: root, includingPropertiesForKeys: nil)
        .filter { $0.lastPathComponent.hasPrefix("frame-") && $0.pathExtension == "png" }
        .sorted { $0.lastPathComponent < $1.lastPathComponent }
    guard !files.isEmpty else { throw ComparisonError("No hay fotogramas en \(directory)") }
    for (index, file) in files.enumerated() {
        let name = String(format: "frame-%06d.png", index)
        guard file.lastPathComponent == name else {
            throw ComparisonError("Se esperaba \(name) en \(directory)")
        }
    }
    return files
}

func decode(_ path: URL) throws -> CGImage {
    guard let source = CGImageSourceCreateWithURL(path as CFURL, nil),
          let frame = CGImageSourceCreateImageAtIndex(source, 0, nil) else {
        throw ComparisonError("No se pudo leer \(path.path)")
    }
    return frame
}

func label(_ text: String, at point: CGPoint, size: CGFloat, color: CGColor, context: CGContext) {
    let attributes: [NSAttributedString.Key: Any] = [
        .init(kCTFontAttributeName as String): CTFontCreateWithName("Helvetica Neue" as CFString, size, nil),
        .init(kCTForegroundColorAttributeName as String): color,
    ]
    let attributed = NSAttributedString(string: text, attributes: attributes)
    context.textPosition = point
    CTLineDraw(CTLineCreateWithAttributedString(attributed), context)
}

func convert(left: [URL], right: [URL], destination: URL, title: String, milestone: Int) throws {
    let leftFirst = try decode(left[0])
    let rightFirst = try decode(right[0])
    let frameWidth = leftFirst.width
    let frameHeight = leftFirst.height
    guard frameWidth == rightFirst.width, frameHeight == rightFirst.height else {
        throw ComparisonError("Las capturas deben tener las mismas dimensiones.")
    }
    let band = 60
    let width = frameWidth * 2
    let height = frameHeight + band * 2
    guard width % 2 == 0, height % 2 == 0 else {
        throw ComparisonError("Las dimensiones para H.264 deben ser pares.")
    }

    let writer = try AVAssetWriter(outputURL: destination, fileType: .mp4)
    let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
        AVVideoCodecKey: AVVideoCodecType.h264,
        AVVideoWidthKey: width,
        AVVideoHeightKey: height,
    ])
    let pixels = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
        kCVPixelBufferWidthKey as String: width,
        kCVPixelBufferHeightKey as String: height,
        kCVPixelBufferCGBitmapContextCompatibilityKey as String: true,
    ])
    guard writer.canAdd(input) else { throw ComparisonError("AVFoundation no puede codificar esta configuración.") }
    writer.add(input)
    guard writer.startWriting() else { throw writer.error ?? ComparisonError("Falló el inicio de la grabación.") }
    writer.startSession(atSourceTime: .zero)
    guard let pixelPool = pixels.pixelBufferPool else { throw ComparisonError("Faltó la memoria para fotogramas.") }

    let rgb = CGColorSpaceCreateDeviceRGB()
    let bitmap = CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue
    let background = CGColor(red: 0.05, green: 0.08, blue: 0.13, alpha: 1)
    let light = CGColor(red: 0.93, green: 0.96, blue: 0.99, alpha: 1)
    let blue = CGColor(red: 0.38, green: 0.76, blue: 0.98, alpha: 1)
    let orange = CGColor(red: 0.99, green: 0.64, blue: 0.40, alpha: 1)
    let framesPerSecond: Int32 = 25
    let count = max(left.count, right.count)

    func render(_ index: Int) throws {
        let pathLeft = left[min(index, left.count - 1)]
        let pathRight = right[min(index, right.count - 1)]
        let sceneLeft = try decode(pathLeft)
        let sceneRight = try decode(pathRight)
        var buffer: CVPixelBuffer?
        let result = CVPixelBufferPoolCreatePixelBuffer(kCFAllocatorDefault, pixelPool, &buffer)
        guard result == kCVReturnSuccess, let buffer else {
            throw ComparisonError("No se pudo reservar el fotograma \(index).")
        }

        CVPixelBufferLockBaseAddress(buffer, [])
        let context = CGContext(data: CVPixelBufferGetBaseAddress(buffer), width: width, height: height,
                                bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(buffer),
                                space: rgb, bitmapInfo: bitmap)
        guard let context else {
            CVPixelBufferUnlockBaseAddress(buffer, [])
            throw ComparisonError("No se pudo crear el contexto de vídeo.")
        }
        context.setFillColor(background)
        context.fill(CGRect(x: 0, y: 0, width: width, height: height))
        context.draw(sceneLeft, in: CGRect(x: 0, y: band, width: frameWidth, height: frameHeight))
        context.draw(sceneRight, in: CGRect(x: frameWidth, y: band, width: frameWidth, height: frameHeight))
        label("NN V4 · 526 entradas", at: CGPoint(x: 24, y: height - 39), size: 28, color: blue, context: context)
        label("NN V5 · 565 entradas", at: CGPoint(x: frameWidth + 24, y: height - 39),
              size: 28, color: orange, context: context)
        let seconds = Double(index) / Double(framesPerSecond)
        let time = String(format: "%.2f s simulados", seconds)
        label("\(title)  ·  \(milestone) M decisiones nuevas  ·  \(time)",
              at: CGPoint(x: 24, y: 21), size: 23, color: light, context: context)
        context.flush()
        CVPixelBufferUnlockBaseAddress(buffer, [])

        let timecode = CMTime(value: Int64(index), timescale: framesPerSecond)
        guard pixels.append(buffer, withPresentationTime: timecode) else {
            throw writer.error ?? ComparisonError("Falló el fotograma \(index).")
        }
    }

    for index in 0..<count {
        while !input.isReadyForMoreMediaData {
            if writer.status == .failed || writer.status == .cancelled {
                throw writer.error ?? ComparisonError("Se interrumpió la grabación.")
            }
            Thread.sleep(forTimeInterval: 0.005)
        }
        try autoreleasepool { try render(index) }
    }
    input.markAsFinished()
    let ended = DispatchSemaphore(value: 0)
    writer.finishWriting { ended.signal() }
    ended.wait()
    guard writer.status == .completed else { throw writer.error ?? ComparisonError("Falló la grabación.") }
}

do {
    let arguments = CommandLine.arguments
    guard (5...6).contains(arguments.count), let milestone = Int(arguments.count == 6 ? arguments[5] : "5") else {
        throw ComparisonError("Usa: swift encode_object_input_movie.swift carpetaV4 carpetaV5 salida.mp4 título [millones]")
    }
    try convert(left: numberedFrames(in: arguments[1]), right: numberedFrames(in: arguments[2]),
                destination: URL(fileURLWithPath: arguments[3]), title: arguments[4], milestone: milestone)
} catch {
    FileHandle.standardError.write(Data("\(error.localizedDescription)\n".utf8))
    exit(1)
}
