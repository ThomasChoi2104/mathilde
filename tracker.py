from __future__ import annotations

import concurrent.futures
import html
import os
import re
import time
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class TrackerError(RuntimeError):
    pass


class ParliamentTracker:
    BILLS = "https://bills-api.parliament.uk"
    MEMBERS = "https://members-api.parliament.uk"
    QUESTIONS = "https://questions-statements-api.parliament.uk"
    HANSARD = "https://hansard.parliament.uk"

    def __init__(self):
        self.timeout = int(os.getenv("HTTP_TIMEOUT", "55"))
        self.max_items = min(int(os.getenv("MAX_RESULTS_PER_SOURCE", "8")), 20)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "UKPolicyTracker/1.0 (+public parliamentary research)"})
        retry = Retry(total=2, connect=2, read=2, backoff_factor=0.8,
                      status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=frozenset(("GET",)))
        self.session.mount("https://", HTTPAdapter(max_retries=retry, pool_connections=12, pool_maxsize=12))
        self._contact_cache: dict[int, tuple[float, list]] = {}

    def _get(self, base, path, params=None):
        try:
            response = self.session.get(base + path, params=params, timeout=self.timeout)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            detail = str(exc).replace(base, "upstream")[:180]
            raise TrackerError(f"Parliament source unavailable ({detail})") from exc
        except ValueError as exc:
            raise TrackerError("Parliament source returned an invalid response") from exc

    @staticmethod
    def _items(payload):
        if isinstance(payload, list):
            return payload
        if not isinstance(payload, dict):
            return []
        for key in ("items", "results", "value"):
            if isinstance(payload.get(key), list):
                return payload[key]
        return []

    @staticmethod
    def _plain(value):
        if value is None:
            return ""
        return BeautifulSoup(html.unescape(str(value)), "html.parser").get_text(" ", strip=True)

    @staticmethod
    def _date(value):
        return str(value or "")[:10]

    def bills(self, topic):
        rows = self._items(self._get(self.BILLS, "/api/v1/Bills", {
            "SearchTerm": topic, "SortOrder": "DateUpdatedDescending", "Take": self.max_items
        }))
        output = []
        for raw in rows:
            bill_id = raw.get("billId") or raw.get("id")
            # The search response already contains the current stage. Avoiding one
            # detail request and one stage request per result keeps Render within
            # its request timeout when Parliament's APIs are busy.
            detail = raw
            latest = raw.get("currentStage") or {}
            sponsor = raw.get("sponsors") or []
            output.append({
                "id": bill_id,
                "title": detail.get("longTitle") or raw.get("longTitle") or raw.get("shortTitle") or raw.get("name"),
                "short_title": detail.get("shortTitle") or raw.get("shortTitle"),
                "summary": detail.get("summary") or detail.get("description") or "",
                "house": detail.get("currentHouse") or raw.get("currentHouse"),
                "stage": latest.get("description") or latest.get("name") or raw.get("currentStage", {}).get("description"),
                "stage_date": self._date(latest.get("stageSittings", [{}])[-1].get("date") if latest.get("stageSittings") else latest.get("date")),
                "last_updated": self._date(detail.get("lastUpdate") or raw.get("lastUpdate")),
                "sponsors": sponsor,
                "url": f"https://bills.parliament.uk/bills/{bill_id}" if bill_id else "",
            })
        return output

    def questions(self, topic):
        payload = self._get(self.QUESTIONS, "/api/writtenquestions/questions", {
            "searchTerm": topic, "expandMember": "true", "take": self.max_items
        })
        return [self._question(x) for x in self._items(payload)]

    def _question(self, x):
        asker = x.get("askingMember") or x.get("member") or {}
        answerer = x.get("answeringMember") or {}
        return {
            "id": x.get("id"), "uin": x.get("uin") or x.get("uIN"),
            "date": self._date(x.get("tabledWhen") or x.get("dateTabled")),
            "title": x.get("heading") or x.get("title") or "Written question",
            "question": self._plain(x.get("questionText") or x.get("question")),
            "answer": self._plain(x.get("answerText") or x.get("answer")),
            "status": x.get("questionStatus") or ("Answered" if x.get("answeredWhen") else "Tabled"),
            "speaker": self._member_ref(asker), "answerer": self._member_ref(answerer),
            "url": x.get("url") or (f"https://questions-statements.parliament.uk/written-questions/detail/{self._date(x.get('tabledWhen'))}/{x.get('uin') or x.get('uIN')}" if x.get("uin") or x.get("uIN") else "")
        }

    def statements(self, topic):
        payload = self._get(self.QUESTIONS, "/api/writtenstatements/statements", {
            "searchTerm": topic, "expandMember": "true", "take": self.max_items
        })
        result = []
        for x in self._items(payload):
            member = x.get("member") or x.get("makingMember") or {}
            result.append({
                "id": x.get("id"), "uin": x.get("uin") or x.get("uIN"),
                "date": self._date(x.get("madeWhen") or x.get("dateMade")),
                "title": x.get("title") or x.get("heading") or "Written statement",
                "text": self._plain(x.get("statementText") or x.get("text") or x.get("content")),
                "speaker": self._member_ref(member),
                "url": x.get("url") or (f"https://questions-statements.parliament.uk/written-statements/detail/{self._date(x.get('madeWhen'))}/{x.get('uin') or x.get('uIN')}" if x.get("uin") or x.get("uIN") else "")
            })
        return result

    def hansard(self, topic):
        # Hansard has no stable public JSON keyword endpoint. Its public search HTML is parsed conservatively.
        url = f"{self.HANSARD}/search?searchTerm={quote_plus(topic)}&orderBy=date"
        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
        except requests.RequestException:
            return []
        soup = BeautifulSoup(response.text, "html.parser")
        output = []
        selectors = [".search-result", ".card-list-item", "li.result", "article"]
        nodes = []
        for selector in selectors:
            nodes = soup.select(selector)
            if nodes:
                break
        for node in nodes[:self.max_items]:
            link = node.select_one("a[href]")
            text = node.get_text(" ", strip=True)
            if not link or len(text) < 25:
                continue
            href = link.get("href", "")
            date_match = re.search(r"\b\d{1,2}\s+[A-Z][a-z]+\s+\d{4}\b", text)
            output.append({"title": link.get_text(" ", strip=True), "date": date_match.group(0) if date_match else "", "text": text[:900], "speaker": {}, "url": href if href.startswith("http") else self.HANSARD + href})
        return output

    @staticmethod
    def _member_ref(raw):
        if not isinstance(raw, dict):
            return {}
        value = raw.get("value") if isinstance(raw.get("value"), dict) else raw
        return {
            "id": value.get("id") or value.get("memberId"),
            "name": value.get("nameDisplayAs") or value.get("displayName") or value.get("name") or value.get("fullTitle"),
            "party": (value.get("latestParty") or {}).get("name") if isinstance(value.get("latestParty"), dict) else value.get("party"),
            "constituency": (value.get("latestHouseMembership") or {}).get("membershipFrom") if isinstance(value.get("latestHouseMembership"), dict) else value.get("constituency")
        }

    def contacts(self, member_id):
        if not member_id:
            return []
        cached = self._contact_cache.get(int(member_id))
        if cached and time.time() - cached[0] < 21600:
            return cached[1]
        data = self._get(self.MEMBERS, f"/api/Members/{int(member_id)}/Contact")
        contacts = []
        for x in self._items(data):
            contacts.append({k: x.get(k) for k in ("type", "email", "phone", "address", "isPreferred") if x.get(k)})
        self._contact_cache[int(member_id)] = (time.time(), contacts)
        return contacts

    def enrich_people(self, sections):
        people = {}
        for section in sections:
            for item in section:
                for key in ("speaker", "answerer"):
                    p = item.get(key) or {}
                    if p.get("id"):
                        people[p["id"]] = {**people.get(p["id"], {}), **p}
            for item in section:
                for sponsor in item.get("sponsors", []) if isinstance(item, dict) else []:
                    p = self._member_ref(sponsor)
                    if p.get("id"):
                        people[p["id"]] = {**people.get(p["id"], {}), **p}
        ids = list(people)[:20]
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            contact_sets = list(pool.map(self.contacts, ids)) if ids else []
        for member_id, contacts in zip(ids, contact_sets):
            p = people[member_id]
            p["contacts"] = contacts
            p["profile_url"] = f"https://members.parliament.uk/member/{member_id}/contact"
            # Do not guess a LinkedIn account; provide a labelled search link.
            p["linkedin_search"] = f"https://www.linkedin.com/search/results/people/?keywords={quote_plus((p.get('name') or '') + ' UK Parliament')}"
        counts = Counter()
        for section in sections:
            for item in section:
                for key in ("speaker", "answerer"):
                    if (item.get(key) or {}).get("id"):
                        counts[(item[key]["id"])] += 1
        return sorted(people.values(), key=lambda p: (-counts[p["id"]], p.get("name") or ""))

    def search(self, topic):
        jobs = {"bills": self.bills, "questions": self.questions, "statements": self.statements, "hansard": self.hansard}
        data, warnings = {}, []
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            future_map = {pool.submit(fn, topic): name for name, fn in jobs.items()}
            for future in concurrent.futures.as_completed(future_map):
                name = future_map[future]
                try:
                    data[name] = future.result()
                except Exception as exc:
                    data[name] = []
                    warnings.append(f"{name.title()} could not be loaded: {exc}")
        data["people"] = self.enrich_people([data.get("bills", []), data.get("questions", []), data.get("statements", [])])
        return {"topic": topic, "generated_at": datetime.now(timezone.utc).isoformat(), "sources": data, "warnings": warnings, "disclaimer": "Results are keyword matches from public parliamentary records, not a legal or exhaustive policy status assessment. Verify important claims at the linked official record."}
