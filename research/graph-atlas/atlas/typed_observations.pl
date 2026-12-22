use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);
use TypedContinuation qw(diagnostics);
use PropertyDiagnostic qw(properties);
use ReportChannels qw(observations);
use ApacheFields qw(log_lines);
use JoinedLogs qw(split_entries);
use JSON::PP;
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use Time::HiRes qw(sleep);

my $root=shift or die 'expected intake root';
my $joined=@ARGV && $ARGV[0] eq '--joined';
my $property=@ARGV && $ARGV[0] eq '--properties';
my $http=@ARGV && $ARGV[0] eq '--http';
my $later=$joined || $property || $http;
die 'unexpected argument' if @ARGV && (!$later || @ARGV>1);
my (%want,%expected,%seen,%skip);
$skip{'QPID-8477'}=1;
$skip{$_->{issue}}=1 for grep {$_->{label} eq 'unassessed'} rows('results/failed-cases.csv');
my @files=('wrapped',map {"wrapped-$_"} qw(thirteenth fourteenth fifteenth sixteenth));
push @files,'wrapped-seventeenth' if $later;
for my $file (@files) {
    for my $r (rows("results/$file.csv")) {
        my ($q,$w)=@$r{qw(issue wave)};
        next if !$r->{primary} || $skip{$q};
        my ($prefix)=split /-/,$q;
        $want{$w}{$w eq 'original' ? '.' : $prefix}{$q}=1;
        die $q if $expected{$q};
        $expected{$q}=$r->{desc_sha256};
    }
}
die 'group' unless keys(%expected)==($later ? 298 : 288);
print $http ? "wave,issue,context,explicit,code\n"
    : $property ? "wave,issue,logs,headers,properties,logs_only,headers_only\n"
    : $joined ? "wave,issue,lines,joined,entries,extra,extra_errors\n"
    : "wave,issue,messages,casts,unique_casts\n";
for my $w (sort keys %want) {
    for my $prefix (sort keys %{$want{$w}}) {
        my @pages=$w eq 'original' ? glob("$root/jira-all-*.json") : glob("$root/$w/jira/$prefix/*.json");
        die $prefix unless @pages;
        open my $h,'-|','jq','-c','--argjson','ids',encode_json($want{$w}{$prefix}),
            '.issues[] | select($ids[.key]) | [.key,.fields.description]',@pages or die $!;
        while (<$h>) {
            my ($q,$text)=@{decode_json($_)};
            $text//='';
            die $q if $seen{$q}++ || sha256_hex(encode_utf8($text)) ne $expected{$q};
            if ($http) {
                my ($logs,$headers)=observations($text);
                my %codes;
                my ($context,$explicit)=(0,0);
                for my $l (@$logs,@$headers) {
                    ++$context if $l=~/\b(?:HTTP\S*|status|response)\b/i && $l=~/\b[45]\d\d\b/;
                    while ($l=~m{\bHTTP(?:/\d(?:\.\d)?)?(?:\h+(?:response|status)(?:\h+code)?)?\h*[:=]?\h+([45]\d\d)\b}ig) {
                        ++$codes{$1};
                        ++$explicit;
                    }
                }
                print join(',',$w,$q,$context,$explicit,join(' ',sort keys %codes)),"\n";
                next;
            }
            if ($property) {
                my ($l,$x)=observations($text);
                print join(',',$w,$q,scalar(@$l),scalar(@$x),scalar(@{properties($l,$x)}),
                    scalar(@{properties($l,[])}),scalar(@{properties([],$x)})),"\n";
                next;
            }
            if ($joined) {
                my @logs=log_lines($text);
                my ($merged,$extra,$errors)=(0,0,0);
                for my $l (@logs) {
                    my $segments=split_entries($l);
                    die $q unless join('',@$segments) eq $l;
                    next if @$segments==1;
                    ++$merged;
                    $extra+=@$segments-1;
                    $errors+=grep {/\d\d:\d\d:\d\d(?:[.,]\d+)?\s+(?:ERROR|FATAL)\s/} @$segments[1..$#$segments];
                }
                print join(',',$w,$q,scalar(@logs),$merged,scalar(@logs)+$extra,$extra,$errors),"\n";
                next;
            }
            my $events=diagnostics($text);
            my @casts=grep {length} map {$_->{transfer}} @$events;
            my %types=map {$_=>1} @casts;
            print join(',',$w,$q,scalar(@$events),scalar(@casts),scalar(keys %types)),"\n";
        }
        close $h or die $prefix;
        sleep 0.1;
    }
}
die 'missing' if keys(%seen)!=keys(%expected);
