"use client";

import Image from "next/image";
import { useActionState, useState } from "react";
import {
  removeOrganizationLogoAction,
  uploadOrganizationLogoAction,
} from "@/app/(workspace)/organization/actions";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { initialAuthFormState } from "@/lib/auth/form-state";

const LOGO_TYPES = ["image/png", "image/jpeg", "image/webp"];
const MAX_LOGO_SIZE = 1024 * 1024;

export function OrganizationLogoPanel({
  organizationId,
  organizationName,
  hasLogo,
  updatedAt,
  editable,
}: {
  organizationId: string;
  organizationName: string;
  hasLogo: boolean;
  updatedAt: string;
  editable: boolean;
}) {
  const uploadAction = uploadOrganizationLogoAction.bind(null, organizationId);
  const removeAction = removeOrganizationLogoAction.bind(null, organizationId);
  const [uploadState, uploadFormAction, uploadPending] = useActionState(
    uploadAction,
    initialAuthFormState,
  );
  const [removeState, removeFormAction, removePending] = useActionState(
    removeAction,
    initialAuthFormState,
  );
  const [fileError, setFileError] = useState("");

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-4">
        {hasLogo ? (
          <Image
            src={`/api/organizations/${encodeURIComponent(organizationId)}/logo?v=${encodeURIComponent(updatedAt)}`}
            alt={`${organizationName} logo`}
            width={80}
            height={80}
            unoptimized
            className="size-20 rounded-2xl border border-white/10 object-cover"
          />
        ) : (
          <div
            className="grid size-20 place-items-center rounded-2xl border border-dashed border-white/15 text-xs text-silver-500"
          >
            No logo
          </div>
        )}
        <div>
          <p className="text-sm font-medium text-silver-100">Studio logo</p>
          <p className="mt-1 text-xs leading-5 text-silver-500">
            PNG, JPEG, or WebP. Maximum file size: 1 MiB.
          </p>
        </div>
      </div>
      {uploadState.formError && <Alert variant="error">{uploadState.formError}</Alert>}
      {uploadState.fieldErrors.file && (
        <Alert variant="error">{uploadState.fieldErrors.file}</Alert>
      )}
      {uploadState.notice && <Alert variant="success">{uploadState.notice}</Alert>}
      {removeState.formError && <Alert variant="error">{removeState.formError}</Alert>}
      {removeState.notice && <Alert variant="success">{removeState.notice}</Alert>}
      {fileError && <Alert variant="error">{fileError}</Alert>}
      {editable && (
        <div className="flex flex-wrap items-end gap-3">
          <form
            action={uploadFormAction}
            className="flex min-w-0 flex-1 flex-wrap items-end gap-3"
            onSubmit={(event) => {
              if (fileError) event.preventDefault();
            }}
          >
            <label className="min-w-48 flex-1 text-xs text-silver-400">
              Choose image
              <input
                type="file"
                name="file"
                accept={LOGO_TYPES.join(",")}
                disabled={uploadPending}
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (!file) {
                    setFileError("");
                  } else if (!LOGO_TYPES.includes(file.type)) {
                    setFileError("Choose a PNG, JPEG, or WebP image.");
                  } else if (file.size > MAX_LOGO_SIZE) {
                    setFileError("Logo files must be 1 MiB or smaller.");
                  } else {
                    setFileError("");
                  }
                }}
                className="mt-2 block w-full text-xs text-silver-300 file:mr-3 file:rounded-lg file:border file:border-white/10 file:bg-white/[0.04] file:px-3 file:py-2 file:text-xs file:text-silver-200"
              />
            </label>
            <Button type="submit" disabled={uploadPending || Boolean(fileError)}>
              {uploadPending ? "Uploading…" : "Upload logo"}
            </Button>
          </form>
          {hasLogo && (
            <form action={removeFormAction}>
              <Button
                type="submit"
                variant="secondary"
                disabled={removePending || uploadPending}
              >
                {removePending ? "Removing…" : "Remove logo"}
              </Button>
            </form>
          )}
        </div>
      )}
    </div>
  );
}
