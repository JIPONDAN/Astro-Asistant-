import os
import random
import string

from flask import Flask, request
from flask_socketio import SocketIO, emit, join_room, leave_room

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

# room_code -> list of socket session ids currently in that room
rooms = {}


def generate_room_code():
    return "".join(random.choices(string.digits, k=4))


@socketio.on("create_room")
def handle_create_room():

    code = generate_room_code()

    while code in rooms:
        code = generate_room_code()

    rooms[code] = [request.sid]

    join_room(code)

    emit("room_created", {"code": code})


@socketio.on("join_room_request")
def handle_join_room(data):

    code = data.get("code", "")

    if code not in rooms or len(rooms[code]) >= 2:

        emit("join_failed", {"reason": "Room not found or full."})

        return

    rooms[code].append(request.sid)

    join_room(code)

    emit("joined_room", {"code": code})

    # Tell the other person in the room someone joined
    emit("peer_joined", {}, room=code, include_self=False)


@socketio.on("signal")
def handle_signal(data):

    code = data.get("code")

    if code:
        emit("signal", data, room=code, include_self=False)


@socketio.on("disconnect")
def handle_disconnect():

    for code, sids in list(rooms.items()):

        if request.sid in sids:

            sids.remove(request.sid)

            emit("peer_left", {}, room=code, include_self=False)

            if len(sids) == 0:
                del rooms[code]


@app.route("/")
def home():
    return """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Astro</title>

<script src="https://cdn.socket.io/4.7.5/socket.io.min.js"></script>

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">

<style>

:root{
    --bg: #0E1117;
    --panel: #161B25;
    --accent: #7FE7C4;
    --text: #F4F1EA;
    --muted: #5B6478;
    --warn: #FF8B6B;
}

*{
    box-sizing:border-box;
}

body{
    font-family:'Inter', sans-serif;
    background:var(--bg);
    color:var(--text);
    margin:0;
    padding:0;
    min-height:100vh;
    display:flex;
    flex-direction:column;
    align-items:center;
}

.topbar{
    width:100%;
    max-width:480px;
    display:flex;
    align-items:center;
    justify-content:center;
    gap:10px;
    padding:24px 20px 8px;
}

.wordmark{
    font-family:'Space Grotesk', sans-serif;
    font-weight:700;
    font-size:22px;
    letter-spacing:0.02em;
}

.orb-wrap{
    width:100%;
    max-width:480px;
    display:flex;
    flex-direction:column;
    align-items:center;
    padding:28px 20px 18px;
}

.orb{
    width:120px;
    height:120px;
    border-radius:50%;
    background:radial-gradient(circle at 35% 30%, #9ff4d9, var(--accent) 55%, #3f9d80 100%);
    box-shadow:0 0 0 0 rgba(127,231,196,0.5);
    animation:breathe 3.4s ease-in-out infinite;
    position:relative;
}

.orb.listening{
    animation:pulseListening 1.4s ease-in-out infinite;
}

@keyframes breathe{
    0%, 100%{ transform:scale(1); box-shadow:0 0 0 0 rgba(127,231,196,0.25); }
    50%{ transform:scale(1.04); box-shadow:0 0 24px 6px rgba(127,231,196,0.18); }
}

@keyframes pulseListening{
    0%, 100%{ transform:scale(1); box-shadow:0 0 0 0 rgba(127,231,196,0.45); }
    50%{ transform:scale(1.09); box-shadow:0 0 36px 14px rgba(127,231,196,0.35); }
}

#status{
    font-family:'Space Grotesk', sans-serif;
    font-size:14px;
    font-weight:500;
    letter-spacing:0.04em;
    text-transform:uppercase;
    color:var(--muted);
    margin:18px 0 0;
    text-align:center;
}

#status.live{
    color:var(--accent);
}

#chat{
    width:100%;
    max-width:480px;
    flex:1;
    padding:8px 20px 100px;
    overflow-y:auto;
    text-align:left;
}

#chat p{
    font-size:15px;
    line-height:1.5;
    margin:0 0 14px;
    padding:10px 14px;
    border-radius:12px;
    max-width:88%;
    background:var(--panel);
    color:var(--text);
}

#chat p.you{
    margin-left:auto;
    background:transparent;
    border:1px solid var(--muted);
    color:var(--text);
}

#chat p.astro{
    border-left:2px solid var(--accent);
}

#callContainer{
    display:flex;
    gap:10px;
    justify-content:center;
    margin:0 0 20px;
    flex-wrap:wrap;
    width:100%;
    max-width:480px;
    padding:0 20px;
}

#callContainer video{
    width:45%;
    max-width:320px;
    background:#000;
    border-radius:14px;
}

a{
    color:var(--accent);
}

</style>

</head>
<body>

<div class="topbar">
    <span class="wordmark">ASTRO</span>
</div>

<div class="orb-wrap">
    <div class="orb" id="orb"></div>
    <p id="status">Starting...</p>
</div>

<div id="callContainer"></div>

<div id="chat"></div>

<script>

function addMessage(msg, who){
    let chat = document.getElementById("chat");

    let cls = who === "you" ? "you" : "astro";

    chat.innerHTML += "<p class='" + cls + "'>" + msg + "</p>";

    chat.scrollTop = chat.scrollHeight;
}

function speak(text){

    let speech = new SpeechSynthesisUtterance(text);

    speech.lang = "en-US";

    speechSynthesis.speak(speech);

    addMessage("Astro: " + text, "astro");
}

// ---- Bible lookup helpers ----

const numberWords = {
    "zero":0,"one":1,"two":2,"three":3,"four":4,"five":5,
    "six":6,"seven":7,"eight":8,"nine":9,"ten":10,
    "eleven":11,"twelve":12,"thirteen":13,"fourteen":14,
    "fifteen":15,"sixteen":16,"seventeen":17,"eighteen":18,
    "nineteen":19,"twenty":20,"thirty":30,"forty":40,"fifty":50,
    "sixty":60,"seventy":70,"eighty":80,"ninety":90
};

function wordsToNumber(text){

    // Replace spoken number words with digits, then join
    // adjacent tens+ones (e.g. "twenty three" -> "23")
    let parts = text.split(" ");
    let result = [];

    for(let i = 0; i < parts.length; i++){

        let word = parts[i];

        if(numberWords.hasOwnProperty(word)){

            let value = numberWords[word];

            let next = parts[i + 1];

            if(value >= 20 && value % 10 === 0 &&
               numberWords.hasOwnProperty(next) &&
               numberWords[next] < 10){

                value += numberWords[next];
                i++;
            }

            result.push(String(value));
        }
        else{
            result.push(word);
        }
    }

    return result.join(" ");
}

function parseBibleReference(text){

    // text is everything after the trigger word, e.g.
    // "john three sixteen" or "1 corinthians 13 4" or
    // "genesis chapter one verse one"

    text = text.replace(/colon/g, " ");
    text = text.replace(/chapter/g, " ");
    text = text.replace(/verse/g, " ");
    text = text.replace(/through|to/g, "-");

    text = wordsToNumber(text);

    text = text.replace(/\\s+/g, " ").trim();

    // Find where the numbers start; everything before is the book name
    let match = text.match(/^([a-zA-Z\\s]+?)\\s+(\\d.*)$/);

    if(!match){
        return null;
    }

    let book = match[1].trim();
    let rest = match[2].trim();

    // rest is like "3 16" or "3 16-18" -> needs to become "3:16"
    let nums = rest.split(" ").filter(n => n.length > 0);

    let reference;

    if(nums.length >= 2){
        reference = book + " " + nums[0] + ":" + nums.slice(1).join("");
    }
    else{
        reference = book + " " + nums[0];
    }

    return reference;
}

function fetchVerse(reference){

    speak("Looking up " + reference);

    let url = "https://bible-api.com/" + encodeURIComponent(reference);

    fetch(url)
    .then(response => {

        if(!response.ok){
            throw new Error("Not found");
        }

        return response.json();
    })
    .then(data => {

        if(data && data.text){

            let cleanText = data.text.replace(/\\n/g, " ").trim();

            speak(data.reference + ". " + cleanText);
        }
        else{
            speak("I couldn't find that verse.");
        }
    })
    .catch(err => {

        speak("I couldn't find that verse. Please try again with a book, chapter, and verse.");

        console.log(err);
    });
}

// ---- Camera state ----

let cameraStream = null;
let cameraVideoEl = null;
let mediaRecorder = null;
let recordedChunks = [];

function openCamera(){

    speak("Opening camera.");

    navigator.mediaDevices.getUserMedia({
        video: true,
        audio: true
    })
    .then(function(stream){

        cameraStream = stream;

        cameraVideoEl = document.createElement("video");

        cameraVideoEl.autoplay = true;
        cameraVideoEl.muted = true;
        cameraVideoEl.srcObject = stream;

        cameraVideoEl.style.width = "100%";
        cameraVideoEl.style.marginTop = "20px";

        document.body.appendChild(cameraVideoEl);
    })
    .catch(function(error){

        speak("Camera permission was denied.");

        console.log(error);
    });
}

function snapPhoto(){

    if(!cameraStream || !cameraVideoEl){

        speak("The camera isn't open yet. Say, Astro open camera, first.");

        return;
    }

    let canvas = document.createElement("canvas");

    canvas.width = cameraVideoEl.videoWidth;
    canvas.height = cameraVideoEl.videoHeight;

    let ctx = canvas.getContext("2d");

    ctx.drawImage(cameraVideoEl, 0, 0, canvas.width, canvas.height);

    canvas.toBlob(function(blob){

        let url = URL.createObjectURL(blob);

        let img = document.createElement("img");

        img.src = url;
        img.style.width = "100%";
        img.style.marginTop = "10px";

        document.body.appendChild(img);

        let link = document.createElement("a");

        link.href = url;
        link.download = "astro_photo_" + Date.now() + ".png";
        link.innerText = "⬇️ Download photo";
        link.style.display = "block";
        link.style.marginTop = "5px";

        document.body.appendChild(link);

        speak("Photo taken.");

    }, "image/png");
}

function startRecording(){

    if(!cameraStream){

        speak("The camera isn't open yet. Say, Astro open camera, first.");

        return;
    }

    if(mediaRecorder && mediaRecorder.state === "recording"){

        speak("I am already recording.");

        return;
    }

    recordedChunks = [];

    mediaRecorder = new MediaRecorder(cameraStream);

    mediaRecorder.ondataavailable = function(event){

        if(event.data && event.data.size > 0){
            recordedChunks.push(event.data);
        }
    };

    mediaRecorder.onstop = function(){

        let blob = new Blob(recordedChunks, { type: "video/webm" });

        let url = URL.createObjectURL(blob);

        let video = document.createElement("video");

        video.src = url;
        video.controls = true;
        video.style.width = "100%";
        video.style.marginTop = "10px";

        document.body.appendChild(video);

        let link = document.createElement("a");

        link.href = url;
        link.download = "astro_video_" + Date.now() + ".webm";
        link.innerText = "⬇️ Download video";
        link.style.display = "block";
        link.style.marginTop = "5px";

        document.body.appendChild(link);
    };

    mediaRecorder.start();

    speak("Recording started.");
}

function stopRecording(){

    if(!mediaRecorder || mediaRecorder.state !== "recording"){

        speak("I'm not recording right now.");

        return;
    }

    mediaRecorder.stop();

    speak("Recording stopped.");
}

// ---- Wikipedia lookup ----

let wikiRemainder = "";

function splitIntoSentences(text){

    let matches = text.match(/[^.!?]+[.!?]+/g);

    if(!matches){
        return [text];
    }

    return matches.map(s => s.trim());
}

function fetchWikipedia(topic){

    speak("Looking up " + topic + " on Wikipedia.");

    let url = "https://en.wikipedia.org/api/rest_v1/page/summary/" +
    encodeURIComponent(topic);

    fetch(url)
    .then(response => {

        if(!response.ok){
            throw new Error("Not found");
        }

        return response.json();
    })
    .then(data => {

        if(data && data.extract){

            let sentences = splitIntoSentences(data.extract);

            let firstPart = sentences.slice(0, 2).join(" ");
            let rest = sentences.slice(2).join(" ");

            wikiRemainder = rest;

            speak(firstPart);

            if(rest.length > 0){
                speak("Say, Astro tell me more, if you want the rest.");
            }
        }
        else{
            speak("I couldn't find anything about that on Wikipedia.");
        }
    })
    .catch(err => {

        speak("I couldn't find anything about that on Wikipedia.");

        console.log(err);
    });
}

function tellMeMore(){

    if(!wikiRemainder || wikiRemainder.length === 0){

        speak("There's nothing more to tell.");

        return;
    }

    speak(wikiRemainder);

    wikiRemainder = "";
}

// ---- Phone dialer ----

function openDialer(spokenNumber){

    let converted = wordsToNumber(spokenNumber);

    // Keep digits and a leading + only; drop spaces/words
    let digits = converted.replace(/[^0-9+]/g, "");

    if(digits.length === 0){

        speak("I didn't catch a phone number.");

        return;
    }

    speak("Opening dialer for " + digits);

    let link = document.createElement("a");

    link.href = "tel:" + digits;

    document.body.appendChild(link);

    link.click();

    link.remove();
}

// ---- Open apps/websites ----

function openFacebook(){

    speak("Opening Facebook.");

    window.open("https://m.facebook.com", "_blank");
}

// ---- Video calling ----

const socket = io();

let localStream = null;
let peerConnection = null;
let currentRoomCode = null;

const rtcConfig = {
    iceServers: [
        { urls: "stun:stun.l.google.com:19302" }
    ]
};

function setupCallContainer(){

    let container = document.getElementById("callContainer");

    container.innerHTML = "";

    let localVideo = document.createElement("video");

    localVideo.id = "localVideo";
    localVideo.autoplay = true;
    localVideo.muted = true;
    localVideo.playsInline = true;

    let remoteVideo = document.createElement("video");

    remoteVideo.id = "remoteVideo";
    remoteVideo.autoplay = true;
    remoteVideo.playsInline = true;

    container.appendChild(localVideo);
    container.appendChild(remoteVideo);

    return { localVideo, remoteVideo };
}

function createPeerConnection(remoteVideoEl){

    peerConnection = new RTCPeerConnection(rtcConfig);

    localStream.getTracks().forEach(track => {
        peerConnection.addTrack(track, localStream);
    });

    peerConnection.ontrack = (event) => {
        remoteVideoEl.srcObject = event.streams[0];
    };

    peerConnection.onicecandidate = (event) => {

        if(event.candidate){

            socket.emit("signal", {
                code: currentRoomCode,
                type: "ice",
                candidate: event.candidate
            });
        }
    };
}

function startCall(){

    navigator.mediaDevices.getUserMedia({ video: true, audio: true })
    .then(stream => {

        localStream = stream;

        let { localVideo } = setupCallContainer();

        localVideo.srcObject = stream;

        socket.emit("create_room");
    })
    .catch(err => {

        speak("I couldn't access your camera or microphone.");

        console.log(err);
    });
}

function joinCall(code){

    navigator.mediaDevices.getUserMedia({ video: true, audio: true })
    .then(stream => {

        localStream = stream;

        let { localVideo } = setupCallContainer();

        localVideo.srcObject = stream;

        currentRoomCode = code;

        socket.emit("join_room_request", { code: code });
    })
    .catch(err => {

        speak("I couldn't access your camera or microphone.");

        console.log(err);
    });
}

function endCall(){

    if(peerConnection){
        peerConnection.close();
        peerConnection = null;
    }

    if(localStream){
        localStream.getTracks().forEach(t => t.stop());
        localStream = null;
    }

    document.getElementById("callContainer").innerHTML = "";

    currentRoomCode = null;

    speak("Call ended.");
}

socket.on("room_created", (data) => {

    currentRoomCode = data.code;

    let spoken = data.code.split("").join(" ");

    speak("I created a room. Your call code is " + spoken + ". Tell the other person to say, Astro join call " + spoken);
});

socket.on("joined_room", (data) => {

    speak("Joined the room. Connecting now.");

    let { remoteVideo } = {
        remoteVideo: document.getElementById("remoteVideo")
    };

    createPeerConnection(remoteVideo);

    peerConnection.createOffer()
    .then(offer => {

        return peerConnection.setLocalDescription(offer)
        .then(() => offer);
    })
    .then(offer => {

        socket.emit("signal", {
            code: currentRoomCode,
            type: "offer",
            offer: offer
        });
    });
});

socket.on("join_failed", (data) => {

    speak("I couldn't join that room. " + (data.reason || ""));
});

socket.on("peer_joined", () => {

    speak("The other person joined. Connecting.");
});

socket.on("peer_left", () => {

    speak("The other person left the call.");
});

socket.on("signal", (data) => {

    if(data.type === "offer"){

        let remoteVideo = document.getElementById("remoteVideo");

        if(!peerConnection){
            createPeerConnection(remoteVideo);
        }

        peerConnection.setRemoteDescription(
            new RTCSessionDescription(data.offer)
        )
        .then(() => peerConnection.createAnswer())
        .then(answer => {

            return peerConnection.setLocalDescription(answer)
            .then(() => answer);
        })
        .then(answer => {

            socket.emit("signal", {
                code: currentRoomCode,
                type: "answer",
                answer: answer
            });
        });
    }
    else if(data.type === "answer"){

        peerConnection.setRemoteDescription(
            new RTCSessionDescription(data.answer)
        );
    }
    else if(data.type === "ice"){

        if(peerConnection){

            peerConnection.addIceCandidate(
                new RTCIceCandidate(data.candidate)
            ).catch(err => console.log(err));
        }
    }
});

const SpeechRecognition =
window.SpeechRecognition ||
window.webkitSpeechRecognition;

if(!SpeechRecognition){
    alert("Speech Recognition not supported.");
}

const recognition = new SpeechRecognition();

recognition.continuous = true;
recognition.interimResults = false;
recognition.lang = "en-US";

recognition.onstart = () => {

    let status = document.getElementById("status");
    let orb = document.getElementById("orb");

    status.innerText = "Listening";
    status.classList.add("live");
    orb.classList.add("listening");
};

recognition.onresult = (event) => {

    let text =
    event.results[event.results.length - 1][0]
    .transcript.toLowerCase();

    addMessage("You: " + text, "you");

    if(!text.includes("astro")){
        return;
    }

    if(text.includes("time")){

        let now = new Date().toLocaleTimeString();

        speak("The time is " + now);
    }

    else if(text.includes("date")){

        let today = new Date().toDateString();

        speak("Today is " + today);
    }

    else if(
        text.includes("hello") ||
        text.includes("hi")
    ){
        speak("Hello. I am Astro.");
    }
    else if(
        text.includes("who made you") ||
        text.includes("who created you") ||
        text.includes("your creator")
    ){
        speak("My creator is Iponj, the owner of Astro Tech The CEO of Astro Tech my creator is a genius theres more to him than meet the eye. for my boss is playful, kind, compassionate and good, he loves humble peopple he admires nature, hate and detest corruptionl .");
        }

        else if(text.includes("your name")){
    speak("My name is Astro, a virtual assistant from Astro Tech. How can I help you?");
}

    else if(text.includes("how are you")){

        speak("I am doing great and you? .");
    }

    else if(
        text.includes("bible") ||
        text.includes("verse") && (text.includes("read") || text.includes("give") || text.includes("say"))
    ){

        let trigger = text.includes("bible") ? "bible" : "verse";

        let afterTrigger = text.split(trigger).slice(1).join(trigger).trim();

        let reference = parseBibleReference(afterTrigger);

        if(reference){
            fetchVerse(reference);
        }
        else{
            speak("Please say a book, chapter, and verse. For example, Astro bible John 3 16.");
        }
    }

    else if(text.includes("add")){

        let numbers = text.match(/\\d+/g);

        if(numbers && numbers.length >= 2){

            let answer =
            Number(numbers[0]) +
            Number(numbers[1]);

            speak("The answer is " + answer);
        }
    }

    else if(
        text.includes("subtract") ||
        text.includes("minus")
    ){

        let numbers = text.match(/\\d+/g);

        if(numbers && numbers.length >= 2){

            let answer =
            Number(numbers[0]) -
            Number(numbers[1]);

            speak("The answer is " + answer);
        }
    }

    else if(
        text.includes("multiply") ||
        text.includes("times")
    ){

        let numbers = text.match(/\\d+/g);

        if(numbers && numbers.length >= 2){

            let answer =
            Number(numbers[0]) *
            Number(numbers[1]);

            speak("The answer is " + answer);
        }
    }

    else if(
        text.includes("divide") ||
        text.includes("divided")
    ){

        let numbers = text.match(/\\d+/g);

        if(numbers && numbers.length >= 2){

            let answer =
            Number(numbers[0]) /
            Number(numbers[1]);

            speak("The answer is " + answer);
        }
    }
    else if(text.includes("open camera")) {

        openCamera();
    }

    else if(
        text.includes("snap") ||
        text.includes("take a picture") ||
        text.includes("take a photo")
    ){
        snapPhoto();
    }

    else if(
        text.includes("stop recording") ||
        text.includes("stop the recording")
    ){
        stopRecording();
    }

    else if(text.includes("record video") || text.includes("start recording")){

        startRecording();
    }

    else if(
        text.includes("tell me more") ||
        text.includes("continue") ||
        text.includes("go on")
    ){
        tellMeMore();
    }

    else if(
        text.includes("wikipedia") ||
        text.includes("what is") ||
        text.includes("who is") ||
        text.includes("tell me about")
    ){

        let trigger;

        if(text.includes("wikipedia")){
            trigger = "wikipedia";
        }
        else if(text.includes("tell me about")){
            trigger = "tell me about";
        }
        else if(text.includes("what is")){
            trigger = "what is";
        }
        else{
            trigger = "who is";
        }

        let topic = text.split(trigger).slice(1).join(trigger).trim();

        topic = topic.replace(/^astro\\s+/, "").trim();

        if(topic.length > 0){
            fetchWikipedia(topic);
        }
        else{
            speak("What would you like to know about?");
        }
    }

    else if(
        text.includes("end call") ||
        text.includes("hang up") ||
        text.includes("leave call")
    ){
        endCall();
    }

    else if(
        text.includes("join call") ||
        text.includes("join the call")
    ){

        let trigger = text.includes("join the call") ? "join the call" : "join call";

        let spoken = text.split(trigger).slice(1).join(trigger).trim();

        let converted = wordsToNumber(spoken);

        let digits = converted.replace(/[^0-9]/g, "");

        if(digits.length > 0){
            joinCall(digits);
        }
        else{
            speak("What's the call code?");
        }
    }

    else if(
        text.includes("start a call") ||
        text.includes("start call") ||
        text.includes("video call")
    ){
        startCall();
    }

    else if(
        text.includes("call") ||
        text.includes("dial") ||
        text.includes("open dialer") ||
        text.includes("open the dialer")
    ){

        let trigger;

        if(text.includes("open the dialer")){
            trigger = "open the dialer";
        }
        else if(text.includes("open dialer")){
            trigger = "open dialer";
        }
        else if(text.includes("dial")){
            trigger = "dial";
        }
        else{
            trigger = "call";
        }

        let spokenNumber = text.split(trigger).slice(1).join(trigger).trim();

        if(spokenNumber.length > 0){
            openDialer(spokenNumber);
        }
        else{
            speak("What number should I dial?");
        }
    }

    else if(text.includes("facebook")){

        openFacebook();
    }

    else{

        speak("Sorry, I don't understand that command yet.");
    }
};

recognition.onerror = () => {
    console.log("Speech error");
};

recognition.onend = () => {

    try{
        recognition.start();
    }
    catch(err){
        console.log(err);
    }
};

recognition.start();

</script>

</body>
</html>
"""

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    socketio.run(app, host="0.0.0.0", port=port)
