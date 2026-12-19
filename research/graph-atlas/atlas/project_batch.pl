use strict;
use warnings;
use FindBin;
use File::Temp qw(tempdir);
use IO::Compress::Gzip qw(gzip);
use Digest::SHA;
use Time::HiRes qw(usleep);
my ($folder,$prefix,$work,$archive) = @ARGV;
die "expected method directory, release prefix and scratch directory\n" unless defined $work && -d $work;
my $dir = tempdir(DIR=>$work,CLEANUP=>1);
my $pace = $ENV{ATLAS_PACE_MS} // 0;
die "invalid pace" unless $pace =~ /^\d+$/;
my (%cases,%build,%rank,@keys);
open my $inv,'<',($archive // "$folder/inventory.csv") or die $!;
my $header_line=defined $archive ? "issue,repo,parent,methods,values,graph,sha256" : "issue,methods,values,graph,bytes,sha256";
die "inventory header" unless <$inv> eq "$header_line\n";
while (<$inv>) {
    chomp;
    my ($k,$n,$v,$id,$size,$hash,$repo,$parent);
    if (defined $archive) { ($k,$repo,$parent,$n,$v,$id,$hash) = split /,/ }
    else { ($k,$n,$v,$id,$size,$hash) = split /,/ }
    die $k if exists $cases{$k} || $k !~ /^[A-Z0-9]+-\d+$/;
    my $path = "$folder/$k.all.tsv.gz";
    my $h;
    if (defined $archive) { open $h,'-|','gzip','-dc',$path or die $! }
    else {
        open $h,'<:raw',$path or die $!;
        die $k unless -s $path == $size;
    }
    die $k unless Digest::SHA->new(256)->addfile($h)->hexdigest eq $hash;
    close $h or die $!;
    $cases{$k}=[$n,$v,$id,$repo,$parent];
    push @keys,$k;
}
die "empty inventory" unless @keys;
for my $tag (qw(build ranks)) {
    open my $h,'<',"$prefix-$tag.csv" or die $!;
    chomp(my $hdr=<$h>);
    my @cols = split /,/,$hdr;
    while (<$h>) {
        chomp;
        my %r;
        @r{@cols} = split /,/,$_,-1;
        next unless $r{scope} eq 'all';
        my $k=$r{issue};
        die "unspecified case $k" unless exists $cases{$k};
        if ($tag eq 'build') {
            my ($n,$v,$id,$repo,$parent) = @{$cases{$k}};
            die "archive $k" if defined $archive && ($repo ne $r{repo} || $parent ne $r{parent});
            die "build $k" if $build{$k}++ || $n != $r{methods} || $v != $r{visited_values} || $id ne $r{digest};
        } else {
            die "ranks $k" if $rank{$k};
            $rank{$k}=\%r;
        }
    }
    close $h or die $!;
}
for my $kind (qw(features targets)) {
    open my $h,'-|','gzip','-dc',"$prefix-$kind.tsv.gz" or die $!;
    my $hdr=<$h>;
    die "schema" unless $kind eq 'features' ? $hdr =~ /^issue\tscope\tmethod\tinitialized(?:\t|\n)/ : $hdr eq "issue\tmethod\n";
    my %opened;
    while (<$h>) {
        usleep($pace*1000) if $pace && $. % 1000 == 0;
        chomp;
        my ($k,$s,$name,$base) = split /\t/,$_ ,5;
        next if $kind eq 'features' && $s ne 'all';
        die $k unless $cases{$k};
        $opened{$k} //= IO::Compress::Gzip->new("$dir/$k-$kind.tsv.gz",Level=>1) or die $!;
        my $out = $opened{$k};
        if ($kind eq 'features') { print $out join("\t",$k,$s,$name,$base),"\n" or die $! }
        else { print $out $_,"\n" or die $! }
    }
    close $h or die $!;
    for my $k (@keys) { $opened{$k}->close or die $k }
}
my $header;
$| = 1;
for my $k (@keys) {
    die $k unless $build{$k} && $rank{$k};
    open my $r,'-|',$^X,"$FindBin::Bin/project_rank.pl",$folder,"$dir/$k",$k,'-' or die $!;
    my $line=<$r>;
    my $result=<$r>;
    die $k if !defined $result || <$r>;
    close $r or die $k;
    if (!$header) { print $line; $header=$line }
    die "header" if $line ne $header;
    chomp($line,$result);
    my %row;
    @row{split /,/,$line} = split /,/,$result;
    die "mismatch $k" unless $row{issue} eq $k && $row{digest} eq $cases{$k}[2] && $row{methods} == $cases{$k}[0]
       && $row{prior} == $rank{$k}{pool} && $row{gold} == $rank{$k}{gold} && $row{pool} == $row{methods}+$row{unmatched};
    print $result,"\n";
}
