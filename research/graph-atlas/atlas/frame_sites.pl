use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use FrameSites qw(sites match_site augment root_hash);
use IO::Uncompress::Gunzip qw(gunzip $GunzipError);
use IO::Compress::Gzip qw(gzip $GzipError);
use AtlasTables qw(rows index_by);
use ApacheFields qw(digest);
use JSON::PP;
use Time::HiRes qw(sleep);
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8 decode_utf8 FB_CROAK);

my ($root,$wave)=@ARGV;
die "FRAME_SITES required" if $ENV{FRAME_ONLY} && !$ENV{FRAME_SITES};
die "root directories" if defined($ENV{FRAME_ORIGINALS}) != defined($ENV{FRAME_UNION});
die "expected cache and wave" unless @ARGV==2 && $wave=~/^(fifteenth|sixteenth|seventeenth|eighteenth)$/;
my $dir="whole/results/$wave";
my $pairs=index_by("results/$wave-pairs.csv","issue");
my $roots=index_by("$dir/root-counts.csv","issue");
my $graphs=index_by("$dir/graphs.csv","issue","view");
my (%wanted,%sites,%names,%matches,%seen,%count,%predictions,%unmatched);
for my $k (sort keys %$pairs) {
    my ($prefix)=split /-/,$k;
    $wanted{$prefix}{$k}=1;
}
for my $prefix (sort keys %wanted) {
    for my $page (sort glob("$root/$wave/jira/$prefix/*.json")) {
        open my $h,'-|','jq','-c','--argjson','ids',encode_json($wanted{$prefix}),
            '.issues[] | select($ids[.key]) | [.key,.fields]', $page or die $!;
        while (<$h>) {
            my ($k,$fields)=@{decode_json($_)};
            die "$k fields" unless !$seen{$k}++ && digest($fields) eq $pairs->{$k}{fields_sha256};
            my @found=sites($fields->{description});
            $sites{$k}=\@found;
            push @{$names{$k}{$_->{name}}},$_ for @found;
        }
        close $h or die $page;
        sleep 0.1;
    }
}
my @keys=sort keys %$pairs;
for my $set (\%seen,$roots) {
    die "coverage" unless join("\t",@keys) eq join("\t",sort keys %$set);
}
open my $h,'-|','xz','-T1','-dc',"$dir/methods.tsv.xz" or die $!;
chomp(my $head=<$h>);
die 'method table' unless $head=~/^issue\tid\tmethod\tproduction\t/;
while (<$h>) {
    my ($k,$id,$method,$prod)=split /\t/,$_,5;
    die "$k unexpected" unless $pairs->{$k};
    ++$count{$k};
    if ($id=~/^u[1-9]\d*$/) {++$unmatched{$k};next}
    die "$k invalid id" unless $id=~/^[1-9]\d*$/ && $id==$count{$k}-($unmatched{$k}//0) && $prod=~/^[01]$/;
    $method=decode_utf8($method,FB_CROAK) if $method=~/[^\x00-\x7f]/;
    next unless $method=~/ ([^ ]+)$/;
    my $name=$1;
    next unless exists $names{$k}{$name};
    for my $pos (@{$names{$k}{$name}}) {
        push @{$matches{$pos}},[$id,$method,$prod] if match_site($pos,$method);
    }
}
close $h or die $?;
my (%features,%points);
for my $k (@keys) {
    my $graph=$graphs->{"$k/all"};
    die "$k pool" unless $graph->{parent} eq $pairs->{$k}{parent} &&
        $graph->{methods}==$count{$k}-($unmatched{$k}//0) && $roots->{$k}{parent} eq $graph->{parent};
    my %stats;
    my $i=0;
    for my $pos (@{$sites{$k}}) {
        ++$i;
        my $m=$matches{$pos}//[];
        if (!@$m) {++$stats{absent};next}
        if (@$m>1) {++$stats{ambiguous};next}
        my ($id,$method,$prod)=@{$m->[0]};
        if (!$prod) {++$stats{nonprod};next}
        ++$stats{$pos->{kind}};
        push @{$points{$k}},[$id,$i,$pos->{kind},$pos->{line},$method];
        next if exists $predictions{$k}{$method};
        $predictions{$k}{$method}=[$id,$i,$pos->{kind},$pos->{line}];
    }
    $features{$k}=\%stats;
}
if (defined $ENV{FRAME_ORIGINALS}) {
    my %data;
    for my $k (@keys) {
        my $g=$graphs->{"$k/all"};
        gunzip "$ENV{FRAME_ORIGINALS}/$k.gz"=>\my $bytes or die $GunzipError;
        my $base=decode_json($bytes);
        die "$k original roots" unless root_hash($base) eq $g->{roots_sha256};
        $data{$k}=JSON::PP->new->canonical->utf8->encode(augment($base,$points{$k}//[]));
    }
    mkdir $ENV{FRAME_UNION} or die $!;
    for my $k (@keys) {
        gzip \$data{$k}=>"$ENV{FRAME_UNION}/$k.gz",Time=>0 or die $GzipError;
    }
}
if (defined $ENV{FRAME_SITES}) {
    open my $projection,'>:encoding(UTF-8)',$ENV{FRAME_SITES} or die $!;
    print $projection "issue\tid\tordinal\tkind\tline\tmethod\n";
    for my $k (@keys) {
        for my $site (@{$points{$k}//[]}) {
            print $projection join("\t",$k,@$site),"\n";
        }
    }
    close $projection or die $!;
    exit 0 if $ENV{FRAME_ONLY};
}
my $audit=index_by("$dir/all-audit.csv","issue");
die "audit coverage" unless keys(%$audit)==@keys;
my %labels;
for my $r (rows("$dir/targets.tsv.gz")) {
    $r->{method}=decode_utf8($r->{method},FB_CROAK);
    die "label coverage" unless $pairs->{$r->{issue}} && !$labels{$r->{issue}}{$r->{method}}++;
}
my @tags=qw(tight spaced bare absent ambiguous nonprod);
print join(',',qw(wave issue primary anchors stack frames),@tags,qw(resolved gold direct first ids sha256)),"\n";
for my $k (@keys) {
    my @resolved=sort {$predictions{$k}{$a}[1]<=>$predictions{$k}{$b}[1]} keys %{$predictions{$k}};
    my @ids=map {join('/',@{$predictions{$k}{$_}})} @resolved;
    my @direct=grep {$labels{$k}{$resolved[$_]}} 0..$#resolved;
    my $n=scalar keys %{$labels{$k}};
    die "$k edits" unless $n==$audit->{$k}{gold};
    die "$k pool" unless $count{$k}==$audit->{$k}{pool} && ($unmatched{$k}//0)==$audit->{$k}{unmatched};
    my $sha=sha256_hex(encode_utf8(join('',map {join("\t",$k,@$_)."\n"} @{$points{$k}//[]})));
    print join(',',$wave,$k,$audit->{$k}{primary},@{$roots->{$k}}{qw(logger stack)},scalar(@{$sites{$k}}),
        (map {$features{$k}{$_}//0} @tags),scalar(@ids),$n,scalar(@direct),(@direct?$direct[0]+1:0),join(' ',@ids),$sha),"\n";
}
