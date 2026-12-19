package FalconContext;
use warnings;
use strict;
use Exporter 'import';
our @EXPORT_OK=qw(layout summarize);

sub layout {
    my ($line,$id)=@_;
    my @ctx=$line=~/\b(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\s+-\s+\[([^\[\]]+)\]\s*~/g;
    return 'unknown' unless @ctx==1;
    return 'thread' if $ctx[0]=~/^[^:]+ - \Q$id\E:/i;
    return 'ndc_tail' if $ctx[0]=~/^[^:]+:[^:]+:[A-Z]+\/.* \Q$id\E$/i;
    return 'ndc_head' if $ctx[0]=~/^[^:]+:\Q$id\E [^:]+:[A-Z]+\//i;
    return 'unknown';
}

sub summarize {
    my ($expected,@lines)=@_;
    my (%seen,%tokens,%forms,%sites,%names);
    for my $l (@lines) {
        next if $seen{$l}++;
        my %ids=map { lc($_)=>1 } $l=~/(?<![a-zA-Z0-9])([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})(?![a-zA-Z0-9])/ig;
        my @valid=grep {!/^[0-]+$/ && !/^[f-]+$/} keys %ids;
        next unless @valid==1;
        my $id=$valid[0];
        $forms{$id}{layout($l,$id)}++;
        $tokens{$id}++;
        if ($l=~/\(([A-Za-z_\$][\w\$]*):([1-9]\d*)\)\s*$/) {
            $sites{$id}{"$1:$2"}=1;
            $names{$id}{$1}=1;
        }
    }
    my @groups=grep {$tokens{$_}>=2} keys %tokens;
    my ($match,$sites,$classes,$count)=(0,0,0,0);
    my %shapes;
    for my $id (@groups) {
        $count+=$tokens{$id};
        $shapes{$_}++ for keys %{$forms{$id}};
        next unless ($forms{$id}{$expected}//0)==$tokens{$id};
        $match++;
        $sites++ if keys(%{$sites{$id}})>1;
        $classes++ if keys(%{$names{$id}})>1;
    }
    return ($expected,join('+',sort keys %shapes),scalar(@groups),$count,$match,$sites,$classes);
}

sub audit {
    my ($root,$sha,@lines)=@_;
    my $repo="$root/tenth/falcon.git";
    my $dir="prism/src/main/java/org/apache/falcon/security";
    my @names=map {"$dir/$_.java"} qw(FalconAuditFilter FalconAuthenticationFilter BasicAuthFilter);
    my $conf='src/conf/log4j.xml';
    open my $ls,'-|','git','--no-replace-objects','-C',$repo,'ls-tree','-r',$sha,'--',@names,$conf or die $!;
    my %code;
    while (<$ls>) {
        my ($blob,$p)=/^\d+ blob ([0-9a-f]{40})\t(.*)$/ or die $sha;
        open my $f,'-|','git','--no-replace-objects','-C',$repo,'cat-file','blob',$blob or die $!;
        local $/;
        $code{$p}=<$f>;
        close $f or die $blob;
    }
    close $ls or die $sha;
    die $sha unless $code{$conf}=~/ConversionPattern" value="%d %-5p - \[%t:%x\] ~ %m \(%c\{1\}:%L\)%n"/;
    my @found;
    for my $n (@names) {
        my $s=$code{$n}//'';
        next unless $s=~/String requestId = UUID\.randomUUID\(\)\.toString\(\);/;
        push @found,'thread' if $s=~/currentThread\.setName\(formatName\(oldName, requestId\)\).*?filterChain\.doFilter\(.*?setHeader\(Servlets\.REQUEST_ID, requestId\).*?currentThread\.setName\(oldName\).*?return oldName \+ " - " \+ requestId;/s;
        push @found,'ndc_tail' if $s=~/NDC\.push\(user .*?getMethod\(\).*?getPathInfo\(\)\);\s+NDC\.push\(requestId\);.*?\.doFilter\(.*?NDC\.pop\(\);\s+NDC\.pop\(\);/s;
    }
    die "producer $sha" unless @found==1;
    return summarize($found[0],@lines);
}
1;
