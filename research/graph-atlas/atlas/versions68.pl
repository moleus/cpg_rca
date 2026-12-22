use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use GithubVersion68 qw(batch first_pass details fingerprint);
use GithubEvidence qw(check_issue);
use Digest::SHA qw(sha256_hex);
use JSON::PP;
use Time::HiRes qw(sleep);
use Fcntl qw(O_CREAT O_EXCL O_WRONLY);
use File::Temp;

my ($dir,@choose)=@ARGV;
die 'usage: versions68.pl PRIVATE_DIR [repo ...]' unless defined $dir && -d $dir;
my $json=JSON::PP->new->canonical->utf8;
my $reg=index_by('results/twentythird-screen-full.csv','repo');
my $families=index_by('results/twentythird-families64.csv','repo');
my $pins=index_by('results/github59.csv','repo');
my %need=map {$_=>1} @choose;
my @reasons=qw(pull not_completed not_bug excluded no_log chronology renamed reopened closure_missing closure_other closure_time edited candidate);
my $store="$dir/checkpoints";
umask 0077;
mkdir $store unless -d $store;
die 'private directory' unless -d $store && !((stat($store))[2]&0077);
$|=1;

sub attempt {
    my ($delay,@arg)=@_;
    sleep $delay;
    my $err=File::Temp->new(DIR=>$dir);
    my $pid=open my $f,'-|';
    die 'fork' unless defined $pid;
    unless ($pid) {
        open STDERR,'>&',$err or die $!;
        exec 'gh','api',@arg or die $!;
    }
    local $/;
    my $raw=<$f>;
    my $ok=close $f;
    my $exit=$?;
    seek $err,0,0 or die $!;
    my $msg=<$err>//'';
    my $kind=$arg[0] eq 'graphql' ? 'graphql' : $arg[0] eq '--paginate' ? 'events' : 'issue';
    my $obj=eval {$json->decode($raw)};
    my ($code)=$msg=~/HTTP\s+(\d{3})/;
    $code//=ref($obj) eq 'HASH' && ($obj->{status}//'')=~/^\d{3}$/ ? $obj->{status} : 0;
    if (!$ok || !ref $obj) {
        my ($type)=$msg=~/\b(timeout|reset|EOF|temporary|connection|TLS|network|unexpected end|no such host|HTTP\/2|stream error|rate limit|forbidden|authentication|denied)\b/i;
        $type//=length($msg) ? 'other' : 'empty';
        my $denied=$msg=~/limit|credential|auth|token|forbidden|not allowed|permission|denied|blocked|login|disabled/i;
        my $temporary=!$denied && ($code=~/^(500|502|503|504|408)$/ ||
            (!$code && $exit==256 && !length($raw//'')));
        warn "API $kind status=$code exit=$exit bytes=".length($raw//"")." reason=$type retryable=".(0+!!$temporary)."\n";
        return undef if $temporary;
    }
    die 'invalid response' unless ref $obj;
    if (!$ok) {
        die 'request failed' unless ref($obj) eq 'HASH' && ref($obj->{errors}) eq 'ARRAY'
            && @{$obj->{errors}} && !grep {($_->{type}//'') ne 'NOT_FOUND'} @{$obj->{errors}};
    }
    return $obj;
}

sub request {
    for my $delay (1.05,5,20,60) {
        my $r=attempt($delay,@_);
        return $r if defined $r;
    }
    die 'temporary API failure';
}

sub query {
    my ($repo,$full,@numbers)=@_;
    my $q=batch($repo,$full,@numbers);
    my $obj=request('graphql','-f',"query=$q");
    my $data=$obj->{data};
    die 'insufficient GraphQL budget' unless $data->{rateLimit}{remaining}>=100;
    my $res=$data->{repository};
    die 'identity' unless $res->{databaseId}==$pins->{$repo}{repo_id};
    my %out;
    for my $n (@numbers) {
        die 'omitted alias' unless exists $res->{"n$n"};
        $out{$n}=$res->{"n$n"};
    }
    return \%out;
}

sub verify {
    my ($link,$n,$v,$record)=@_;
    my $url="repos/apache/$link->{repo}/issues/$n";
    my $r=request($url);
    $record->{rest}=fingerprint($r);
    my $gate=check_issue($link,$r,undef,undef,0);
    return $gate unless $gate eq 'events_missing';
    my $pages=request('--paginate','--slurp',"$url/events?per_page=100");
    die 'events' unless ref($pages) eq 'ARRAY' && @$pages && !grep {ref($_) ne 'ARRAY'} @$pages;
    my @events=map {@$_} @$pages;
    my %seen;
    die 'event duplicate' if grep {!defined $_->{id} || $seen{$_->{id}}++} @events;
    $record->{events}=fingerprint($pages);
    $record->{pages}=scalar @$pages;
    $record->{text}=fingerprint([@$r{qw(title body)}]);
    $record->{revision}=$v->{lastEditedAt} if exists $v->{lastEditedAt};
    return check_issue($link,$r,\@events,$v,1);
}

print join(',',qw(repo links complete unknown explicit null rest events),@reasons,'receipts'),"\n";
for my $repo (sort keys %$reg) {
    next if @choose && !delete $need{$repo};
    die 'ineligible' unless $reg->{$repo}{eligible} && $families->{$repo}{sample} && $repo=~/^[a-z0-9-]+$/;
    my @input=rows("$dir/$repo.links");
    my $rows=join '',map {join(',',@$_{qw(issue repo parent fix committed)})."\n"} @input;
    die 'population' unless @input==$reg->{$repo}{unique} && sha256_hex($rows) eq $reg->{$repo}{sha256};
    my (%items,@numbers,%link,%file);
    for my $l (@input) {
        my ($n)=$l->{issue}=~/-(\d+)$/;
        die 'key' unless $l->{repo} eq $repo && !$link{$n};
        $link{$n}=$l;
        my $key=fingerprint($l);
        my $f=$file{$n}="$store/$key.json";
        if (-e $f) {
            open my $h,'<:raw',$f or die $!;
            my $r=$json->decode(do {local $/; <$h>});
            close $h or die $!;
            die 'receipt' unless $r->{key} eq $key && defined $r->{reason};
            $items{$n}=$r;
        } else {
            push @numbers,$n;
        }
    }
    while (@numbers) {
        my @part=splice @numbers,0,50;
        my $p=query($repo,0,@part);
        my @verify=grep {first_pass($p->{$_},$_) eq 'verify'} @part;
        my $v=@verify ? query($repo,1,@verify) : {};
        for my $n (@part) {
            my $a=$p->{$n};
            my $r={key=>fingerprint($link{$n}),summary=>fingerprint([$a]),at=>time};
            if (ref($a) eq 'HASH' && exists $a->{lastEditedAt}) {
                $r->{explicit}=1;
                $r->{null}=defined($a->{lastEditedAt}) ? 0 : 1;
            }
            my $reason=first_pass($a,$n);
            if ($reason eq 'verify') {
                my $b=$v->{$n};
                $r->{detail}=fingerprint([$b]);
                $reason=details($link{$n},$b);
                $reason='changed' if ($b->{id}//'') ne $a->{id};
                $reason=verify($link{$n},$n,$b,$r) if $reason eq 'rest';
            }
            $r->{reason}=$reason;
            my $f=$file{$n};
            sysopen my $out,"$f.$$",O_CREAT|O_EXCL|O_WRONLY,0600 or die $!;
            print $out $json->encode($r),"\n" or die $!;
            close $out or die $!;
            die 'race' if -e $f;
            rename "$f.$$",$f or die $!;
            $items{$n}=$r;
        }
    }
    die 'incomplete' unless keys(%items)==@input;
    my %count=map {$_=>0} (@reasons,qw(unknown complete explicit null rest events));
    for my $r (values %items) {
        for my $k (qw(explicit null rest events)) { $count{$k}++ if $r->{$k} }
        if (grep {$_ eq $r->{reason}} @reasons) {
            $count{$r->{reason}}++;
            $count{complete}++;
        } else {
            $count{unknown}++;
        }
    }
    my $all=fingerprint([map {$items{$_}} sort {$a<=>$b} keys %items]);
    print join(',',$repo,scalar @input,@count{qw(complete unknown explicit null rest events),@reasons},$all),"\n";
}
die 'unknown selection' if keys %need;
