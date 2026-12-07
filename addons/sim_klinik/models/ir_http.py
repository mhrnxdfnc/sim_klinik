import time
from odoo import api, http, models, SUPERUSER_ID
from odoo.http import request


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _get_session_idle_timeout_seconds(cls, env=None):
        """Ambil batas waktu tidak aktif sesi (detik) dari ir.config_parameter.
        Mendukung parameter OCA `inactive_session_time_out_delay` dan `sim_klinik.session_idle_timeout_seconds`
        (default produksi = 1800 detik / 30 menit sesuai KNF-02 / TC-15).
        """
        try:
            active_env = env or request.env
            icp = active_env['ir.config_parameter'].with_user(SUPERUSER_ID)
            raw_val = (
                icp.get_param('inactive_session_time_out_delay')
                or icp.get_param('sim_klinik.session_idle_timeout_seconds')
                or '1800'
            )
            timeout_s = float(raw_val)
            return timeout_s if timeout_s > 0 else 1800.0
        except Exception:
            return 1800.0

    @classmethod
    def _check_and_update_session_idle_timeout(cls, req=None):
        """KNF-02 / TC-15 (BUG012):
        Bekerja bersama OCA `auth_session_timeout` (berbasis mtime file sesi) serta mencatat
        timestamp `sim_klinik_last_activity` di dalam dict session. Jika selisih waktu melebihi
        batas timeout (1800 detik produksi, atau 60 detik saat pengujian), sesi di-logout otomatis.
        """
        active_req = req if req is not None else request
        try:
            sess = getattr(active_req, 'session', None)
        except RuntimeError:
            return False
        if sess is None:
            return False
        if sess.uid is None:
            return False

        now_ts = time.time()
        timeout_s = cls._get_session_idle_timeout_seconds(env=getattr(active_req, 'env', None))
        last_activity = sess.get('sim_klinik_last_activity')

        if last_activity is not None:
            try:
                elapsed = now_ts - float(last_activity)
            except (ValueError, TypeError):
                elapsed = 0.0
            if elapsed > timeout_s:
                sess.logout(keep_db=True)
                try:
                    active_req.env = api.Environment(active_req.env.cr, None, sess.context)
                except Exception:
                    pass
                return True

        sess['sim_klinik_last_activity'] = now_ts
        return False

    @classmethod
    def _authenticate_explicit(cls, auth):
        cls._check_and_update_session_idle_timeout()
        return super()._authenticate_explicit(auth)
