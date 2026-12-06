import {
  S3Client,
  PutObjectCommand,
  HeadBucketCommand,
  CreateBucketCommand,
  GetObjectCommand,
  ListObjectsV2Command,
  DeleteObjectsCommand,
} from '@aws-sdk/client-s3';
import { getSignedUrl } from '@aws-sdk/s3-request-presigner';
import fs from 'fs';
import { config } from '../config';

export type StorageTier = 'ssd' | 'hdd';

export function resolveStorageKey(key: string, tier: StorageTier = 'hdd'): string {
  const clean = key.trim().replace(/^\/+/, '');
  if (clean.startsWith('ssd/') || clean.startsWith('hdd/')) {
    return clean;
  }
  return `${tier}/${clean}`;
}

export class MinioStorageClient {
  private client: S3Client;
  private bucket: string;

  constructor() {
    this.bucket = config.MINIO_BUCKET;
    this.client = new S3Client({
      endpoint: config.MINIO_ENDPOINT,
      region: config.S3_REGION,
      credentials: {
        accessKeyId: config.MINIO_ACCESS_KEY,
        secretAccessKey: config.MINIO_SECRET_KEY,
      },
      forcePathStyle: true,
      tls: config.MINIO_USE_SSL,
    });
  }

  /**
   * Verifies bucket exists or creates it if absent.
   */
  async ensureBucketExists(): Promise<void> {
    try {
      await this.client.send(new HeadBucketCommand({ Bucket: this.bucket }));
      console.log(`[Storage] S3 bucket '${this.bucket}' is ready.`);
    } catch (err: any) {
      if (err.name === 'NotFound' || err.$metadata?.httpStatusCode === 404) {
        console.log(`[Storage] Bucket '${this.bucket}' not found. Attempting to create...`);
        try {
          await this.client.send(new CreateBucketCommand({ Bucket: this.bucket }));
          console.log(`[Storage] Created bucket '${this.bucket}'.`);
        } catch (createErr: any) {
          console.warn(`[Storage] Could not auto-create bucket '${this.bucket}': ${createErr.message}`);
        }
      } else {
        console.warn(`[Storage] Could not verify bucket '${this.bucket}': ${err.message}`);
      }
    }
  }

  /**
   * Uploads a localized file to tiered S3 storage (default: hdd/<key>).
   */
  async uploadFile(
    filePath: string,
    s3Key: string,
    contentType: string = 'audio/mpeg',
    tier: StorageTier = 'hdd'
  ): Promise<{ s3Key: string; s3Uri: string; presignedUrl: string }> {
    const finalKey = resolveStorageKey(s3Key, tier);
    const fileStream = fs.createReadStream(filePath);
    const stats = fs.statSync(filePath);

    const uploadCommand = new PutObjectCommand({
      Bucket: this.bucket,
      Key: finalKey,
      Body: fileStream,
      ContentLength: stats.size,
      ContentType: contentType,
    });

    await this.client.send(uploadCommand);
    const s3Uri = `s3://${this.bucket}/${finalKey}`;
    console.log(`[Storage] Successfully uploaded ${stats.size} bytes to ${s3Uri}`);

    let presignedUrl = '';
    if (config.ENABLE_PREVIEW_URL) {
      try {
        const getCommand = new GetObjectCommand({ Bucket: this.bucket, Key: finalKey });
        presignedUrl = await getSignedUrl(this.client, getCommand, {
          expiresIn: config.PREVIEW_URL_EXPIRES_IN_SECONDS,
        });
      } catch (e) {
        console.warn('[Storage] Could not generate presigned URL:', e);
      }
    }

    return { s3Key: finalKey, s3Uri, presignedUrl };
  }

  /**
   * Deletes all objects belonging to a meeting under hdd/meetings/{meetingId}/ (and legacy meetings/{meetingId}/).
   */
  async deleteMeeting(meetingId: string): Promise<number> {
    const cleanId = meetingId
      .trim()
      .replace(/^(hdd\/|ssd\/)?meetings\//, '')
      .replace(/\/.*$/, '');

    let totalDeleted = 0;
    for (const prefix of [`hdd/meetings/${cleanId}/`, `meetings/${cleanId}/`]) {
      const listRes = await this.client.send(
        new ListObjectsV2Command({
          Bucket: this.bucket,
          Prefix: prefix,
        })
      );

      if (!listRes.Contents || listRes.Contents.length === 0) {
        continue;
      }

      const deleteObjects = listRes.Contents
        .filter((obj) => Boolean(obj.Key))
        .map((obj) => ({ Key: obj.Key! }));
      if (deleteObjects.length === 0) continue;

      await this.client.send(
        new DeleteObjectsCommand({
          Bucket: this.bucket,
          Delete: { Objects: deleteObjects },
        })
      );
      totalDeleted += deleteObjects.length;
    }

    console.log(`[Storage] Deleted ${totalDeleted} objects for meeting ${cleanId}`);
    return totalDeleted;
  }
}

export const storageClient = new MinioStorageClient();
